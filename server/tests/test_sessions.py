"""로그인 세션 만료 (ADR-0039): 30일 쓰지 않으면, 또는 로그인한 지 90일이 되면 끝난다."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

import signals.services.account_service as account_service
from signals.adapters.db.account_repo import SqlAlchemyAccountRepository
from signals.adapters.db.tables import SessionRow
from signals.core.database import make_session_factory
from signals.domain.accounts.membership import AUTH_REQUIRED, AuthRequired, VerifiedIdentity
from signals.domain.accounts.session import ABSOLUTE, IDLE, SESSION_EXPIRED, TOUCH_EVERY, is_expired, needs_touch
from signals.services.account_service import AccountService, token_hash
from tests.databases import database_urls, fresh_engine
from tests.test_accounts import _client, _signup

START = datetime(2026, 12, 1, 0, 0, tzinfo=UTC)
SECOND = timedelta(seconds=1)


class Clock:
    """테스트가 시각을 정한다. 서비스의 utcnow를 이것으로 바꿔 끼운다."""

    def __init__(self, monkeypatch) -> None:
        self.now = START
        monkeypatch.setattr(account_service, "utcnow", lambda: self.now)

    def pass_(self, delta: timedelta) -> None:
        self.now += delta


def test_idle_session_ends_exactly_at_thirty_days():
    assert not is_expired(START, START, START + IDLE - SECOND)
    assert is_expired(START, START, START + IDLE)


def test_session_in_use_still_ends_at_ninety_days_after_login():
    used = START + ABSOLUTE - timedelta(hours=1)
    assert not is_expired(START, used, START + ABSOLUTE - SECOND)
    assert is_expired(START, used, START + ABSOLUTE)


def test_last_used_is_rewritten_at_most_once_an_hour():
    assert not needs_touch(START, START + TOUCH_EVERY - SECOND)
    assert needs_touch(START, START + TOUCH_EVERY)


async def _signed_up(factory, subject: str = "sub-1"):
    async with factory() as session:
        return await AccountService(SqlAlchemyAccountRepository(session)).signup(
            VerifiedIdentity("google", subject, f"{subject}@example.com"),
            age_affirmed=True,
            terms_agreed=True,
            marketing_opt_in=False,
            region="KR",
            china_notice_accepted=False,
        )


async def _authenticate(factory, token: str):
    async with factory() as session:
        return await AccountService(SqlAlchemyAccountRepository(session)).authenticate(token)


async def _sessions(factory) -> dict[str, datetime | None]:
    async with factory() as session:
        rows = await session.scalars(select(SessionRow))
        return {row.token_hash: row.last_used_at for row in rows}


@pytest.mark.parametrize("url", database_urls())
def test_using_the_session_keeps_it_alive_and_stopping_ends_it(url, monkeypatch):
    clock = Clock(monkeypatch)

    async def scenario():
        engine = await fresh_engine(url)
        factory = make_session_factory(engine)
        try:
            member, token, _ = await _signed_up(factory)
            # 20일마다 쓰면 30일 규칙에 걸리지 않는다.
            for _ in range(4):
                clock.pass_(timedelta(days=20))
                assert (await _authenticate(factory, token)).id == member.id
            # 80일째까지 썼다. 여기서 30일을 쉬면 끝난다(그 전에 90일도 지난다).
            clock.pass_(timedelta(days=30))
            with pytest.raises(AuthRequired) as expired:
                await _authenticate(factory, token)
            # 만료된 세션은 지워져서, 다음부터는 처음 보는 토큰과 같다.
            with pytest.raises(AuthRequired) as gone:
                await _authenticate(factory, token)
            return expired.value.reason, gone.value.reason, await _sessions(factory)
        finally:
            await engine.dispose()

    expired, gone, left = asyncio.run(scenario())
    assert expired == SESSION_EXPIRED
    assert gone == AUTH_REQUIRED
    assert left == {}


@pytest.mark.parametrize("url", database_urls())
def test_ninety_days_after_login_ends_a_session_that_was_used_every_day(url, monkeypatch):
    clock = Clock(monkeypatch)

    async def scenario():
        engine = await fresh_engine(url)
        factory = make_session_factory(engine)
        try:
            _, token, _ = await _signed_up(factory)
            for _ in range(89):
                clock.pass_(timedelta(days=1))
                await _authenticate(factory, token)
            clock.pass_(timedelta(days=1))
            with pytest.raises(AuthRequired) as expired:
                await _authenticate(factory, token)
            return expired.value.reason
        finally:
            await engine.dispose()

    assert asyncio.run(scenario()) == SESSION_EXPIRED


def test_last_used_is_written_only_after_an_hour_has_passed(monkeypatch):
    clock = Clock(monkeypatch)

    async def scenario():
        engine = await fresh_engine(database_urls()[0].values[0])
        factory = make_session_factory(engine)
        try:
            _, token, _ = await _signed_up(factory)
            hashed = token_hash(token)
            clock.pass_(timedelta(minutes=59))
            await _authenticate(factory, token)
            before = (await _sessions(factory))[hashed]
            clock.pass_(timedelta(minutes=1))
            await _authenticate(factory, token)
            first = (await _sessions(factory))[hashed]
            clock.pass_(timedelta(minutes=30))
            await _authenticate(factory, token)
            second = (await _sessions(factory))[hashed]
            return before, first, second
        finally:
            await engine.dispose()

    before, first, second = asyncio.run(scenario())
    assert before is None
    assert first == START + timedelta(hours=1)
    assert second == first


@pytest.mark.parametrize("url", database_urls())
def test_purge_removes_only_expired_sessions(url, monkeypatch):
    clock = Clock(monkeypatch)

    async def scenario():
        engine = await fresh_engine(url)
        factory = make_session_factory(engine)
        try:
            _, idle, _ = await _signed_up(factory, "idle")  # 로그인만 하고 쓰지 않는다
            _, old, _ = await _signed_up(factory, "old")  # 계속 쓰지만 90일이 지난다
            clock.pass_(timedelta(days=25))
            await _authenticate(factory, old)
            _, fresh, _ = await _signed_up(factory, "fresh")  # 25일째에 로그인
            for _ in range(2):  # 50일째, 75일째에 둘 다 쓴다
                clock.pass_(timedelta(days=25))
                await _authenticate(factory, old)
                await _authenticate(factory, fresh)
            # 90일째: idle은 한 번도 쓰지 않았고, old는 로그인 90일째다. fresh는 로그인 65일째, 15일 전에 썼다.
            clock.pass_(timedelta(days=15))
            async with factory() as session:
                removed = await AccountService(SqlAlchemyAccountRepository(session)).purge_expired_sessions()
            return removed, set(await _sessions(factory)), token_hash(fresh)
        finally:
            await engine.dispose()

    removed, left, fresh_hash = asyncio.run(scenario())
    assert removed == 2
    assert left == {fresh_hash}


def test_expired_session_gets_401_with_a_reason_and_logging_in_again_works(tmp_path, monkeypatch):
    clock = Clock(monkeypatch)
    with _client(tmp_path, monkeypatch) as client:
        token = client.post("/v1/accounts/signup", json=_signup()).json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        assert client.get("/v1/accounts/me", headers=headers).status_code == 200

        clock.pass_(IDLE)
        expired = client.get("/v1/accounts/me", headers=headers)
        again = client.post(
            "/v1/accounts/login", json={"provider": "google", "credential": "person-a", "redirect_uri": "postmessage"}
        )
        fresh = client.get("/v1/accounts/me", headers={"Authorization": f"Bearer {again.json()['token']}"})

    assert expired.status_code == 401
    assert expired.json()["detail"] == SESSION_EXPIRED
    assert again.status_code == 200
    assert fresh.status_code == 200
