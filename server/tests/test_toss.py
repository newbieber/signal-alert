"""TossMarketData는 토큰을 내부에서 관리하고, 401을 받으면 토큰을 한 번 새로 받는다."""

import asyncio
from datetime import UTC, datetime

import httpx
import pytest

from signals.adapters.market_data import toss
from signals.adapters.market_data.toss import TossError, TossMarketData
from signals.services.ports import MarketDataError, RateLimited


def _source() -> TossMarketData:
    return TossMarketData("id", "secret")


def test_token_is_fetched_once_and_reused(monkeypatch):
    tokens: list[str] = []

    async def fake_token(client, cid, secret):
        tokens.append("t1")
        return "t1"

    async def fake_fetch(client, token, symbol, count=200):
        return []

    monkeypatch.setattr(toss, "fetch_token", fake_token)
    monkeypatch.setattr(toss, "fetch_daily", fake_fetch)

    async def scenario():
        source = _source()
        await source.fetch_daily("SOXL")
        await source.fetch_daily("005930")

    asyncio.run(scenario())
    assert tokens == ["t1"]


def test_401_refreshes_the_token_once(monkeypatch):
    issued = iter(["t1", "t2"])
    used: list[str] = []

    async def fake_token(client, cid, secret):
        return next(issued)

    async def fake_fetch(client, token, symbol, count=200):
        used.append(token)
        if token == "t1":
            raise TossError("HTTP 401", status=401)
        return []

    monkeypatch.setattr(toss, "fetch_token", fake_token)
    monkeypatch.setattr(toss, "fetch_daily", fake_fetch)
    assert asyncio.run(_source().fetch_daily("SOXL")) == []
    assert used == ["t1", "t2"]


def test_other_errors_bubble_up_as_market_data_error(monkeypatch):
    async def fake_token(client, cid, secret):
        return "t1"

    async def fake_fetch(client, token, symbol, count=200):
        raise TossError("HTTP 500", status=500)

    monkeypatch.setattr(toss, "fetch_token", fake_token)
    monkeypatch.setattr(toss, "fetch_daily", fake_fetch)
    with pytest.raises(MarketDataError):
        asyncio.run(_source().fetch_daily("SOXL"))


def test_http_error_body_is_turned_into_toss_error():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "t1"})
        return httpx.Response(403, json={"error": {"code": "IP_NOT_ALLOWED", "message": "허용 IP 아님"}})

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            await TossMarketData("id", "secret", http=client).fetch_daily("SOXL")

    with pytest.raises(TossError) as caught:
        asyncio.run(scenario())
    assert caught.value.status == 403
    assert "IP_NOT_ALLOWED" in str(caught.value)


def _page_source(handler) -> TossMarketData:
    def route(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth2/token":
            return httpx.Response(200, json={"access_token": "t1"})
        return handler(request)

    return TossMarketData("id", "secret", http=httpx.AsyncClient(transport=httpx.MockTransport(route)))


def test_page_sends_before_with_an_encoded_offset_and_reads_next_before():
    """토스 문서: before의 + 는 %2B로 인코딩해야 한다. nextBefore는 그 쪽의 가장 오래된 봉 시각이다 (OpenAPI 1.2.28)."""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(
            200,
            json={
                "result": {
                    "candles": [
                        {
                            "timestamp": "2026-03-24T00:00:00+09:00",
                            "openPrice": "71200",
                            "highPrice": "71800",
                            "lowPrice": "71000",
                            "closePrice": "71600",
                            "volume": "2984000",
                            "currency": "KRW",
                        }
                    ],
                    "nextBefore": "2026-03-24T00:00:00+09:00",
                }
            },
        )

    page = asyncio.run(_page_source(handler).fetch_daily_page("005930", datetime(2026, 3, 25, tzinfo=UTC)))

    assert "before=2026-03-25T00%3A00%3A00%2B00%3A00" in seen[0]
    assert page.next_before == datetime(2026, 3, 23, 15, 0, tzinfo=UTC)
    assert len(page.candles) == 1


def test_last_page_has_no_next_before():
    def handler(request: httpx.Request) -> httpx.Response:
        assert "before" not in request.url.params
        return httpx.Response(200, json={"result": {"candles": [], "nextBefore": None}})

    page = asyncio.run(_page_source(handler).fetch_daily_page("005930", None))

    assert page.next_before is None and page.candles == []


def test_429_becomes_rate_limited_with_retry_after():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "3"}, json={"error": {"code": "rate-limited"}})

    with pytest.raises(RateLimited) as caught:
        asyncio.run(_page_source(handler).fetch_daily_page("005930", None))

    assert caught.value.retry_after == 3
    assert isinstance(caught.value, MarketDataError)
