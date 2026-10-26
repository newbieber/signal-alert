import asyncio
import base64
import json
from contextlib import contextmanager
from datetime import datetime, timezone

import httpx
from fastapi.testclient import TestClient

from hujimoto.api.app import create_app
from hujimoto.core.config import Settings
from hujimoto.core.database import Base, make_engine, make_session_factory
from hujimoto.domain.accounts.membership import (
    ALREADY_JOINED,
    AUTH_REQUIRED,
    BAD_REDIRECT,
    CHINA_NOTICE,
    NOT_JOINED,
    PROVIDER_LATER,
    UNDER_14,
    Member,
    SignupRejected,
    VerifiedIdentity,
    alerts_allowed,
)
from hujimoto.domain.accounts.membership import GoogleNotConfigured
from hujimoto.repositories.account_repo import SqlAlchemyAccountRepository
from hujimoto.repositories.google_identity import GoogleIdentity, identity_from_id_token
from hujimoto.repositories.tables import MemberRow
from hujimoto.services.account_service import AccountService, token_hash
from tests.test_http import _settings, _skip_schedule


class FakeGoogle:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self.email = "a@example.com"

    async def exchange(self, code: str, redirect_uri: str) -> VerifiedIdentity:
        self.calls.append(code)
        if code == "do-not-call":
            raise AssertionError("구글에 요청하면 안 됩니다.")
        if code == "bad":
            raise SignupRejected("구글이 이 로그인을 확인하지 않았습니다.")
        if code == "person-b":
            return VerifiedIdentity("google", "sub-b", "b@example.com")
        return VerifiedIdentity("google", "sub-a", self.email)


def _signup(**overrides) -> dict:
    body = {
        "provider": "google",
        "credential": "person-a",
        "redirect_uri": "postmessage",
        "age_affirmed": True,
        "marketing_opt_in": False,
        "region": "KR",
        "china_notice_accepted": False,
    }
    body.update(overrides)
    return body


def _login(**overrides) -> dict:
    body = {"provider": "google", "credential": "person-a", "redirect_uri": "postmessage"}
    body.update(overrides)
    return body


@contextmanager
def _client(tmp_path, monkeypatch, google: FakeGoogle | None = None, **settings):
    monkeypatch.setattr("hujimoto.api.app.schedule_loop", _skip_schedule)
    app = create_app(_settings(tmp_path).model_copy(update=settings), identity_source=google or FakeGoogle())
    with TestClient(app) as client:
        yield client


def test_member_table_does_not_have_extra_personal_fields():
    names = set(MemberRow.__table__.columns.keys())
    assert "password" not in names
    assert "birthdate" not in names
    assert "phone" not in names
    assert "name" not in names
    assert "gender" not in names


def test_under_14_is_rejected_before_google(tmp_path, monkeypatch):
    google = FakeGoogle()
    with _client(tmp_path, monkeypatch, google) as client:
        response = client.post("/v1/accounts/signup", json=_signup(age_affirmed=False, credential="do-not-call"))
    assert response.status_code == 400
    assert response.json()["detail"] == UNDER_14
    assert google.calls == []


def test_optional_marketing_refusal_still_signs_up(tmp_path, monkeypatch):
    with _client(tmp_path, monkeypatch) as client:
        response = client.post("/v1/accounts/signup", json=_signup(marketing_opt_in=False))
    assert response.status_code == 200
    assert response.json()["member"]["marketing_opt_in"] is False
    assert response.json()["member"]["email"] == "a@example.com"


def test_china_notice_is_required_and_other_regions_skip_it(tmp_path, monkeypatch):
    google = FakeGoogle()
    with _client(tmp_path, monkeypatch, google) as client:
        blocked = client.post(
            "/v1/accounts/signup",
            json=_signup(region="CN", china_notice_accepted=False, credential="do-not-call"),
        )
        allowed = client.post("/v1/accounts/signup", json=_signup(region="KR"))
    assert blocked.status_code == 400
    assert blocked.json()["detail"] == CHINA_NOTICE
    assert allowed.status_code == 200
    assert allowed.json()["member"]["china_notice_at"] is None
    assert google.calls == ["person-a"]


def test_china_signup_records_the_notice_time(tmp_path, monkeypatch):
    with _client(tmp_path, monkeypatch) as client:
        response = client.post(
            "/v1/accounts/signup",
            json=_signup(region="CN", china_notice_accepted=True),
        )
    assert response.status_code == 200
    assert response.json()["member"]["china_notice_at"] is not None


def test_unconnected_provider_and_bad_redirect_do_not_call_google(tmp_path, monkeypatch):
    google = FakeGoogle()
    with _client(tmp_path, monkeypatch, google) as client:
        apple = client.post("/v1/accounts/signup", json=_signup(provider="apple", credential="do-not-call"))
        redirect = client.post(
            "/v1/accounts/signup",
            json=_signup(redirect_uri="https://evil.example/callback", credential="do-not-call"),
        )
    assert apple.status_code == 400
    assert apple.json()["detail"] == PROVIDER_LATER
    assert redirect.status_code == 400
    assert redirect.json()["detail"] == BAD_REDIRECT
    assert google.calls == []


def test_signup_rejects_password_and_birthdate(tmp_path, monkeypatch):
    google = FakeGoogle()
    with _client(tmp_path, monkeypatch, google) as client:
        password = client.post("/v1/accounts/signup", json=_signup(password="secret"))
        birthdate = client.post("/v1/accounts/signup", json=_signup(birthdate="2010-01-01"))
    assert password.status_code == 422
    assert birthdate.status_code == 422
    assert google.calls == []


def test_login_rights_withdrawal_and_rejoin(tmp_path, monkeypatch):
    google = FakeGoogle()
    with _client(tmp_path, monkeypatch, google) as client:
        created = client.post("/v1/accounts/signup", json=_signup())
        token = created.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        assert client.get("/v1/accounts/me").status_code == 401
        viewed = client.get("/v1/accounts/me", headers=headers)
        assert viewed.json()["subject"] == "sub-a"
        corrected = client.patch("/v1/accounts/me", headers=headers, json={"marketing_opt_in": True})
        assert corrected.json()["marketing_opt_in"] is True
        refused = client.patch("/v1/accounts/me", headers=headers, json={"marketing_opt_in": False})
        assert refused.json()["marketing_opt_in"] is False
        stopped = client.post("/v1/accounts/me/suspension", headers=headers)
        assert stopped.json()["processing_suspended"] is True
        resumed = client.delete("/v1/accounts/me/suspension", headers=headers)
        assert resumed.json()["processing_suspended"] is False
        duplicate = client.post("/v1/accounts/signup", json=_signup())
        assert duplicate.status_code == 409
        assert duplicate.json()["detail"] == ALREADY_JOINED
        google.email = "next@example.com"
        again = client.post("/v1/accounts/login", json=_login())
        assert again.json()["member"]["email"] == "next@example.com"
        old = client.delete("/v1/accounts/me", headers=headers)
        assert old.status_code == 204
        assert client.get("/v1/accounts/me", headers=headers).status_code == 401
        missing = client.post("/v1/accounts/login", json=_login())
        assert missing.status_code == 404
        assert missing.json()["detail"] == NOT_JOINED
        rejoined = client.post("/v1/accounts/signup", json=_signup())
        assert rejoined.status_code == 200
        assert client.get("/v1/accounts/me", headers={"Authorization": "Bearer no-token"}).json()["detail"] == AUTH_REQUIRED


def test_logout_drops_only_that_session(tmp_path, monkeypatch):
    with _client(tmp_path, monkeypatch) as client:
        token = client.post("/v1/accounts/signup", json=_signup()).json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        assert client.delete("/v1/accounts/session", headers=headers).status_code == 204
        assert client.get("/v1/accounts/me", headers=headers).status_code == 401


def test_privacy_document_matches_what_signup_stores(tmp_path, monkeypatch):
    with _client(tmp_path, monkeypatch, privacy_contact="privacy@example.com") as client:
        body = client.get("/v1/privacy").json()
    text = json.dumps(body, ensure_ascii=False)
    assert "동의 칸을 두지 않습니다" in text
    assert "거절해도 가입할 수 있습니다" in text
    assert "비밀번호" in text
    assert "로그인한 화면에서" in text
    assert "privacy@example.com" in text
    assert body["version"] == "2026-10-22"


def test_alerts_skip_suspended_members():
    moment = datetime(2026, 10, 22, tzinfo=timezone.utc)
    member = Member(
        id="1",
        provider="google",
        subject="sub",
        email=None,
        marketing_opt_in=False,
        processing_suspended=True,
        age_affirmed_at=moment,
        china_notice_at=None,
        policy_version="2026-10-22",
        created_at=moment,
    )
    assert alerts_allowed(member) is False


def test_session_stores_a_hash_and_withdrawal_clears_the_link():
    asyncio.run(_hash_and_delete())


async def _hash_and_delete() -> None:
    engine = make_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = make_session_factory(engine)
    async with factory() as session:
        repo = SqlAlchemyAccountRepository(session)
        service = AccountService(repo, session)
        member, token, _access = await service.signup(
            VerifiedIdentity("google", "sub-1", "a@example.com"),
            age_affirmed=True,
            marketing_opt_in=False,
            region="KR",
            china_notice_accepted=False,
        )
        assert token_hash(token) in await repo.session_hashes()
        assert token not in await repo.session_hashes()
        await service.withdraw(member)
        assert await repo.find("google", "sub-1") is None
        assert await repo.logs_for_member(member.id) == 0
        assert await repo.member_by_token_hash(token_hash(token)) is None
    await engine.dispose()


def _jwt(payload: dict) -> str:
    body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")
    return f"header.{body}.sig"


def test_google_id_token_keeps_verified_email_only():
    payload = {
        "sub": "sub-1",
        "aud": "client",
        "iss": "https://accounts.google.com",
        "exp": 9_999_999_999,
        "email": "a@example.com",
        "email_verified": True,
        "name": "Kim",
    }
    identity = identity_from_id_token(_jwt(payload), "client", 1)
    assert identity.subject == "sub-1"
    assert identity.email == "a@example.com"
    payload["email_verified"] = False
    assert identity_from_id_token(_jwt(payload), "client", 1).email is None


def test_google_exchange_uses_the_token_endpoint_and_ignores_the_access_token():
    asyncio.run(_exchange())


async def _exchange() -> None:
    seen: dict[str, str] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["body"] = request.content.decode()
        token = _jwt(
            {
                "sub": "sub-1",
                "aud": "client",
                "iss": "accounts.google.com",
                "exp": 9_999_999_999,
                "email": "a@example.com",
                "email_verified": "true",
            }
        )
        return httpx.Response(200, json={"id_token": token, "access_token": "do-not-store"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    identity = await GoogleIdentity("client", "secret", http=client).exchange("auth-code", "postmessage")
    await client.aclose()
    assert identity.email == "a@example.com"
    assert "oauth2.googleapis.com/token" in seen["url"]
    assert "auth-code" in seen["body"]
    assert "do-not-store" not in repr(identity)


def test_missing_google_config_does_not_call_the_network():
    asyncio.run(_no_network())


async def _no_network() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("network")

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    google = GoogleIdentity("", "", http=client)
    try:
        await google.exchange("code", "postmessage")
    except GoogleNotConfigured:
        pass
    else:
        raise AssertionError("설정이 없으면 실패해야 합니다.")
    await client.aclose()
