"""TossMarketData는 토큰을 안에서 다룬다. 401이 오면 한 번 새로 받는다."""

import pytest

from signals.repositories import toss
from signals.repositories.base import MarketDataError
from signals.repositories.toss import TossError, TossMarketData


def test_token_is_fetched_once_and_reused(monkeypatch):
    tokens: list[str] = []
    monkeypatch.setattr(toss, "fetch_token", lambda cid, secret: tokens.append("t1") or "t1")
    monkeypatch.setattr(toss, "fetch_daily", lambda token, symbol, count=200: [])

    source = TossMarketData("id", "secret")
    source.fetch_daily("SOXL")
    source.fetch_daily("005930")
    assert tokens == ["t1"]


def test_401_refreshes_the_token_once(monkeypatch):
    issued = iter(["t1", "t2"])
    used: list[str] = []
    monkeypatch.setattr(toss, "fetch_token", lambda cid, secret: next(issued))

    def fake_fetch(token, symbol, count=200):
        used.append(token)
        if token == "t1":
            raise TossError("HTTP 401", status=401)
        return []

    monkeypatch.setattr(toss, "fetch_daily", fake_fetch)
    assert TossMarketData("id", "secret").fetch_daily("SOXL") == []
    assert used == ["t1", "t2"]


def test_other_errors_bubble_up_as_market_data_error(monkeypatch):
    monkeypatch.setattr(toss, "fetch_token", lambda cid, secret: "t1")

    def fake_fetch(token, symbol, count=200):
        raise TossError("HTTP 500", status=500)

    monkeypatch.setattr(toss, "fetch_daily", fake_fetch)
    with pytest.raises(MarketDataError):
        TossMarketData("id", "secret").fetch_daily("SOXL")
