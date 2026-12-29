"""보안 헤더 (ADR-0042). 모든 응답에 붙는다."""

from fastapi.testclient import TestClient

from signals.adapters.cache.memory_rate import MemoryRateCounter
from signals.api.app import create_app
from signals.api.security_headers import API_CSP, HSTS
from tests.test_accounts import FakeGoogle, _signup
from tests.test_http import _settings


def _app(tmp_path, **update):
    return create_app(
        _settings(tmp_path).model_copy(update=update), identity_source=FakeGoogle(), rate_counter=MemoryRateCounter()
    )


def _assert_basic(headers) -> None:
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["referrer-policy"] == "no-referrer"
    assert headers["x-frame-options"] == "DENY"
    assert headers["content-security-policy"] == API_CSP


def test_every_kind_of_response_carries_the_headers(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        ok = client.get("/v1/support")
        missing = client.get("/v1/nothing-here")
        invalid = client.get("/v1/app-versions/android")
        unauthorized = client.get("/v1/accounts/me")
    assert (ok.status_code, missing.status_code, invalid.status_code, unauthorized.status_code) == (200, 404, 422, 401)
    for response in (ok, missing, invalid, unauthorized):
        _assert_basic(response.headers)


def test_rate_limited_and_preflight_responses_carry_them_too(tmp_path):
    origin = {"Origin": "http://127.0.0.1:5173"}
    with TestClient(_app(tmp_path, rate_limit=1)) as client:
        client.get("/v1/support")
        blocked = client.get("/v1/support")
        preflight = client.options("/v1/support", headers={**origin, "Access-Control-Request-Method": "GET"})
    assert blocked.status_code == 429
    _assert_basic(blocked.headers)
    _assert_basic(preflight.headers)


def test_csp_allows_nothing_and_forbids_framing():
    assert "default-src 'none'" in API_CSP
    assert "frame-ancestors 'none'" in API_CSP
    assert "unsafe" not in API_CSP
    assert "*" not in API_CSP


def test_api_docs_page_keeps_working_without_the_csp(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        docs = client.get("/docs")
        schema = client.get("/openapi.json")
    assert docs.status_code == 200
    assert "content-security-policy" not in docs.headers
    assert "content-security-policy" not in schema.headers
    # 문서 화면도 다른 사이트의 틀 안에는 넣지 못한다.
    assert docs.headers["x-frame-options"] == "DENY"
    assert docs.headers["x-content-type-options"] == "nosniff"


def test_hsts_is_off_by_default_and_on_when_configured(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        assert "strict-transport-security" not in client.get("/v1/support").headers
    with TestClient(_app(tmp_path, hsts=True)) as client:
        assert client.get("/v1/support").headers["strict-transport-security"] == HSTS
    assert "max-age=31536000" in HSTS


def test_responses_to_a_signed_in_member_are_not_stored_but_public_ones_may_be(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        token = client.post("/v1/accounts/signup", json=_signup()).json()["token"]
        mine = client.get("/v1/accounts/me", headers={"Authorization": f"Bearer {token}"})
        rejected = client.get("/v1/accounts/me", headers={"Authorization": "Bearer wrong"})
        public = client.get("/v1/support")
    assert mine.headers["cache-control"] == "no-store"
    assert rejected.headers["cache-control"] == "no-store"
    assert "cache-control" not in public.headers


def test_cors_headers_are_still_there_next_to_the_security_headers(tmp_path):
    with TestClient(_app(tmp_path)) as client:
        response = client.get("/v1/support", headers={"Origin": "http://127.0.0.1:5173"})
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
    _assert_basic(response.headers)
