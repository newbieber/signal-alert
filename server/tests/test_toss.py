"""TossMarketData는 토큰을 내부에서 관리하고, 401을 받으면 토큰을 한 번 새로 받는다."""

import asyncio

import httpx
import pytest

from signals.adapters.market_data import toss
from signals.adapters.market_data.toss import TossError, TossMarketData
from signals.services.ports import MarketDataError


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
