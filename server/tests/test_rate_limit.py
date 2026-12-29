"""요청 횟수 제한 (ADR-0040): 한 주소가 1분에 일반 API 120번, 로그인·가입 10번."""

import asyncio
import os
from urllib.parse import urlparse

import pytest
from fastapi.testclient import TestClient

from signals.adapters.cache.memory_rate import SWEEP_AT, MemoryRateCounter
from signals.api.app import create_app
from signals.domain.limits.rate import RateRule, client_address, counter_key, group_for, is_over, retry_message
from signals.services.ports import RateCounterError
from tests.test_accounts import FakeGoogle, _login
from tests.test_http import _settings

REDIS_URL = os.environ.get("SIGNAL_TEST_REDIS_URL")


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class BrokenCounter:
    def __init__(self) -> None:
        self.calls = 0

    async def hit(self, key, window_seconds):
        self.calls += 1
        raise RateCounterError("요청 횟수를 세지 못했습니다: 연결 거부")

    async def close(self):
        return None


def test_login_and_signup_are_counted_apart_and_health_and_preflight_are_not_counted():
    assert group_for("POST", "/v1/accounts/login") == "auth"
    assert group_for("POST", "/v1/accounts/signup") == "auth"
    assert group_for("GET", "/v1/symbols") == "api"
    assert group_for("GET", "/v1/accounts/me") == "api"
    assert group_for("GET", "/") is None
    assert group_for("OPTIONS", "/v1/accounts/login") is None


def test_over_means_strictly_more_than_the_limit_and_zero_turns_it_off():
    assert not is_over(120, RateRule(120))
    assert is_over(121, RateRule(120))
    assert not is_over(10_000, RateRule(0))


def test_forwarded_header_uses_the_last_address_which_our_proxy_wrote():
    assert client_address("10.0.0.1", None) == "10.0.0.1"
    assert client_address("10.0.0.1", "203.0.113.7") == "203.0.113.7"
    # 앞쪽은 보낸 쪽이 지어낼 수 있다. 맨 뒤만 믿는다.
    assert client_address("10.0.0.1", "1.1.1.1, 203.0.113.7") == "203.0.113.7"
    assert client_address("10.0.0.1", " , ") == "10.0.0.1"
    assert client_address(None, None) == "unknown"


def test_counter_key_does_not_contain_the_address_and_groups_do_not_share():
    key = counter_key("api", "203.0.113.7")
    assert "203.0.113.7" not in key
    assert key == counter_key("api", "203.0.113.7")
    assert key != counter_key("auth", "203.0.113.7")
    assert key != counter_key("api", "203.0.113.8")


def test_memory_counter_counts_within_a_window_and_starts_over_after_it():
    clock = Clock()
    counter = MemoryRateCounter(clock)

    async def go():
        first = await counter.hit("k", 60)
        clock.now += 20
        second = await counter.hit("k", 60)
        other = await counter.hit("other", 60)
        clock.now += 40  # 처음 센 뒤 딱 60초
        after = await counter.hit("k", 60)
        return first, second, other, after

    first, second, other, after = asyncio.run(go())
    assert first == (1, 60)
    assert second == (2, 40)
    assert other == (1, 60)
    assert after == (1, 60)


def test_memory_counter_forgets_a_finished_window_within_two_minutes():
    clock = Clock()
    counter = MemoryRateCounter(clock)

    async def go():
        await counter.hit("gone", 60)
        clock.now += 119
        await counter.hit("someone-else", 60)
        return set(counter._windows)

    assert asyncio.run(go()) == {"someone-else"}


def test_memory_counter_drops_finished_windows_instead_of_growing_forever():
    clock = Clock()
    counter = MemoryRateCounter(clock)

    async def go():
        for index in range(SWEEP_AT):
            await counter.hit(f"k{index}", 60)
        clock.now += 61
        await counter.hit("new", 60)
        return len(counter._windows)

    assert asyncio.run(go()) == 1


def _app(tmp_path, counter=None, **update):
    return create_app(_settings(tmp_path).model_copy(update=update), identity_source=FakeGoogle(), rate_counter=counter)


def test_requests_over_the_limit_get_429_with_retry_after_and_a_reason(tmp_path):
    clock = Clock()
    with TestClient(_app(tmp_path, MemoryRateCounter(clock), rate_limit=3)) as client:
        allowed = [client.get("/v1/support").status_code for _ in range(3)]
        clock.now += 15
        blocked = client.get("/v1/notices")
        clock.now += 45
        after = client.get("/v1/support")
    assert allowed == [200, 200, 200]
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"] == "45"
    assert blocked.json()["detail"] == retry_message(45)
    assert after.status_code == 200


def test_login_attempts_have_their_own_smaller_limit(tmp_path):
    with TestClient(_app(tmp_path, MemoryRateCounter(Clock()), auth_rate_limit=2, rate_limit=100)) as client:
        tries = [client.post("/v1/accounts/login", json=_login()).status_code for _ in range(3)]
        still_browsing = client.get("/v1/support")
    # 가입하지 않은 사람이라 로그인은 거절되지만(4xx), 세 번째는 시도 자체가 막힌다.
    assert tries[:2] == [tries[0], tries[0]] and tries[0] != 429
    assert tries[2] == 429
    assert still_browsing.status_code == 200


def test_health_check_is_never_limited(tmp_path):
    with TestClient(_app(tmp_path, MemoryRateCounter(Clock()), rate_limit=1)) as client:
        assert [client.get("/").status_code for _ in range(5)] == [200] * 5


def test_zero_turns_the_limit_off(tmp_path):
    with TestClient(_app(tmp_path, MemoryRateCounter(Clock()), rate_limit=0)) as client:
        assert {client.get("/v1/support").status_code for _ in range(30)} == {200}


def test_blocked_response_still_carries_cors_headers_so_the_web_can_read_it(tmp_path):
    origin = {"Origin": "http://127.0.0.1:5173"}
    with TestClient(_app(tmp_path, MemoryRateCounter(Clock()), rate_limit=1)) as client:
        client.get("/v1/support", headers=origin)
        blocked = client.get("/v1/support", headers=origin)
        preflight = [
            client.options("/v1/support", headers={**origin, "Access-Control-Request-Method": "GET"}).status_code
            for _ in range(3)
        ]
    assert blocked.status_code == 429
    assert blocked.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
    assert preflight == [200, 200, 200]


def test_each_address_is_counted_on_its_own_when_the_proxy_header_is_trusted(tmp_path):
    with TestClient(_app(tmp_path, MemoryRateCounter(Clock()), rate_limit=1, client_ip_header="X-Forwarded-For")) as c:
        first = c.get("/v1/support", headers={"X-Forwarded-For": "203.0.113.7"})
        same = c.get("/v1/support", headers={"X-Forwarded-For": "9.9.9.9, 203.0.113.7"})
        other = c.get("/v1/support", headers={"X-Forwarded-For": "203.0.113.8"})
    assert (first.status_code, same.status_code, other.status_code) == (200, 429, 200)


def test_the_proxy_header_is_ignored_unless_it_is_configured(tmp_path):
    with TestClient(_app(tmp_path, MemoryRateCounter(Clock()), rate_limit=1)) as client:
        first = client.get("/v1/support", headers={"X-Forwarded-For": "203.0.113.7"})
        # 주소를 바꿔 적어도 같은 곳에서 온 요청으로 센다.
        spoofed = client.get("/v1/support", headers={"X-Forwarded-For": "203.0.113.8"})
    assert (first.status_code, spoofed.status_code) == (200, 429)


def test_when_the_counter_is_down_requests_pass_and_the_log_is_not_flooded(tmp_path, capsys):
    counter = BrokenCounter()
    with TestClient(_app(tmp_path, counter, rate_limit=1)) as client:
        codes = [client.get("/v1/support").status_code for _ in range(5)]
    assert codes == [200] * 5
    assert counter.calls == 5
    assert capsys.readouterr().out.count("제한 없이 통과시킵니다") == 1


def test_default_limits_are_120_and_10_a_minute(tmp_path):
    settings = _settings(tmp_path)
    assert (settings.rate_limit, settings.auth_rate_limit, settings.client_ip_header) == (120, 10, "")


@pytest.mark.skipif(not REDIS_URL, reason="SIGNAL_TEST_REDIS_URL가 없어 Redis는 건너뜀")
def test_redis_counter_counts_and_lets_the_key_expire_with_the_window():
    from redis.asyncio import Redis

    from signals.adapters.cache.redis_rate import RedisRateCounter

    assert urlparse(REDIS_URL).path.lstrip("/") not in ("", "0"), "테스트가 DB를 비우므로 0번이 아닌 DB만 쓴다"

    async def go():
        raw = Redis.from_url(REDIS_URL)
        await raw.flushdb()
        counter = RedisRateCounter(REDIS_URL)
        try:
            first = await counter.hit("rate:api:test", 60)
            second = await counter.hit("rate:api:test", 60)
            other = await counter.hit("rate:auth:test", 60)
            ttl = await raw.ttl("rate:api:test")
            return first, second, other, ttl
        finally:
            await counter.close()
            await raw.flushdb()
            await raw.aclose()

    first, second, other, ttl = asyncio.run(go())
    assert first[0] == 1 and second[0] == 2 and other[0] == 1
    assert 0 < ttl <= 60
    assert 0 < second[1] <= 60


def test_redis_counter_raises_its_own_error_when_redis_is_unreachable():
    # 아무도 듣지 않는 포트라 Redis 없이도 돈다.
    from signals.adapters.cache.redis_rate import RedisRateCounter

    async def go():
        counter = RedisRateCounter("redis://127.0.0.1:1/15")
        try:
            await counter.hit("rate:api:test", 60)
        finally:
            await counter.close()

    with pytest.raises(RateCounterError):
        asyncio.run(go())
