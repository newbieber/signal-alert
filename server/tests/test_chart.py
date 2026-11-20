"""차트 API `GET /v1/symbols/{symbol}/chart` (ADR-0023).

저장한 일봉만 읽고 과거는 before로 쪽 단위로 준다. 처음 여는 종목만 토스를 한 번 불러 최신 쪽을 저장한다.
"""

import asyncio
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from signals.adapters.db.candle_repo import candle_repositories
from signals.adapters.db.stock_repo import stock_repositories
from signals.adapters.db.tables import create_tables
from signals.api.app import create_app
from signals.core.config import Settings
from signals.core.database import make_engine, make_session_factory
from signals.domain.checking.market import Candle
from signals.domain.stocks.listing import ListedStock
from signals.services.ports import CandlePage, MarketDataError, RateLimited

NOW = datetime(2026, 11, 19, 3, 0, tzinfo=UTC)  # 서울 12:00, 11-19 봉은 장중
SAMSUNG = ListedStock("005930", "삼성전자", "KOSPI", "STOCK", True, "KR7005930003")
HYNIX = ListedStock("000660", "SK하이닉스", "KOSPI", "STOCK", True, "KR7000660001")


def _weekdays(first: date, last: date) -> list[date]:
    days, day = [], first
    while day <= last:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(days=1)
    return days


def _candle(day: date, close: float = 72000.0) -> Candle:
    at = datetime(day.year, day.month, day.day, tzinfo=UTC) - timedelta(hours=9)
    return Candle(at, 71600.0, 72300.0, 71500.0, close, 3521000, "KRW")


class FakeToss:
    def __init__(self, days: list[date], error: Exception | None = None) -> None:
        self._candles = [_candle(day) for day in days]
        self._error = error
        self.calls = 0

    async def fetch_daily_page(self, symbol, before, count=200):
        self.calls += 1
        if self._error is not None:
            raise self._error
        return CandlePage(self._candles[-count:], None)


def _client(tmp_path: Path, source, stored: list[date] | None = None, views=None, identity=None) -> TestClient:
    url = "sqlite+aiosqlite:///" + (tmp_path / "signal.db").as_posix()

    async def seed():
        engine = make_engine(url)
        await create_tables(engine)
        factory = make_session_factory(engine)
        async with stock_repositories(factory)() as repo:
            await repo.sync_exchange("KOSPI", [SAMSUNG, HYNIX], NOW)
            await repo.commit()
            stock = await repo.stock_by_symbol("005930")
        if stored:
            async with candle_repositories(factory)() as repo:
                await repo.save_daily(stock.id, "KR", [_candle(day) for day in stored], NOW)
                await repo.commit()
        await engine.dispose()

    asyncio.run(seed())
    settings = Settings(
        slack_webhook_url="https://example.invalid",
        tossinvest_client_id="id",
        tossinvest_client_secret="secret",
        database_url=url,
    )
    return TestClient(create_app(settings, identity_source=identity, market_data=source, views=views))


def test_first_open_fetches_the_latest_page_once_and_shows_it(tmp_path, monkeypatch):
    import signals.api.v1.stocks as stocks_api

    monkeypatch.setattr(stocks_api, "datetime", _FrozenDatetime)
    source = FakeToss(_weekdays(date(2025, 1, 1), date(2026, 11, 19)))
    with _client(tmp_path, source) as client:
        first = client.get("/v1/symbols/005930/chart").json()
        again = client.get("/v1/symbols/005930/chart").json()

    assert source.calls == 1  # 두 번째부터는 저장한 일봉만 읽는다
    assert first == again
    assert len(first["candles"]) == 199  # 11-19 장중 봉은 저장하지 않는다
    assert first["candles"][-1] == {
        "session_date": "2026-11-18",
        "open": 71600.0,
        "high": 72300.0,
        "low": 71500.0,
        "close": 72000.0,
        "volume": 3521000,
    }
    assert (first["symbol"], first["name"], first["market"], first["currency"]) == ("005930", "삼성전자", "KR", "KRW")
    assert first["backfilled"] is False  # 과거는 다음 백필이 채운다
    assert first["next_before"] is None


def test_pages_go_back_without_overlap_and_end_with_null(tmp_path):
    stored = _weekdays(date(2025, 1, 1), date(2026, 11, 18))[-450:]
    source = FakeToss([])
    with _client(tmp_path, source, stored) as client:
        pages, before = [], None
        while True:
            params = {} if before is None else {"before": before}
            body = client.get("/v1/symbols/005930/chart", params=params).json()
            pages.append(body)
            before = body["next_before"]
            if before is None:
                break

    assert source.calls == 0
    assert [len(page["candles"]) for page in pages] == [200, 200, 50]
    days = [bar["session_date"] for page in reversed(pages) for bar in page["candles"]]
    assert days == [day.isoformat() for day in stored]  # 겹침도 빈 날도 없다
    assert pages[0]["next_before"] == pages[0]["candles"][0]["session_date"]


def test_before_on_a_stock_with_nothing_stored_does_not_call_toss(tmp_path):
    source = FakeToss(_weekdays(date(2026, 1, 1), date(2026, 11, 19)))
    with _client(tmp_path, source) as client:
        body = client.get("/v1/symbols/005930/chart", params={"before": "2026-01-01"}).json()
    assert (body["candles"], source.calls) == ([], 0)


def test_unknown_symbol_is_404(tmp_path):
    with _client(tmp_path, FakeToss([])) as client:
        response = client.get("/v1/symbols/999999/chart")
    assert response.status_code == 404
    assert response.json() == {"detail": "종목을 찾을 수 없습니다: 999999"}


def test_first_open_fails_fast_with_503_when_toss_fails_and_does_not_wait_on_429(tmp_path):
    for error in (MarketDataError("HTTP 500"), RateLimited("429", retry_after=30)):
        source = FakeToss([], error=error)
        folder = tmp_path / type(error).__name__
        folder.mkdir()
        with _client(folder, source) as client:
            response = client.get("/v1/symbols/005930/chart")
        assert response.status_code == 503
        assert response.json() == {"detail": "시세를 받지 못했습니다. 잠시 뒤 다시 시도해 주세요."}
        assert source.calls == 1


def test_limit_is_bounded(tmp_path):
    with _client(tmp_path, FakeToss([])) as client:
        assert client.get("/v1/symbols/005930/chart", params={"limit": 0}).status_code == 422
        assert client.get("/v1/symbols/005930/chart", params={"limit": 1001}).status_code == 422


class _FrozenDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW if tz is None else NOW.astimezone(tz)


def test_search_endpoint_returns_matches_in_order_and_rejects_an_empty_query(tmp_path):
    with _client(tmp_path, FakeToss([])) as client:
        body = client.get("/v1/symbols", params={"q": "sk"}).json()
        empty = client.get("/v1/symbols", params={"q": ""})
        missing = client.get("/v1/symbols")
        none = client.get("/v1/symbols", params={"q": "없는종목"}).json()

    assert body == {
        "results": [{"symbol": "000660", "name": "SK하이닉스", "market": "KR", "exchange": "KOSPI", "is_listed": True}]
    }
    assert (empty.status_code, missing.status_code) == (422, 422)
    assert none == {"results": []}


class RecordingViews:
    """조회 수 세기를 기록만 하는 가짜 (ViewCounter)."""

    def __init__(self) -> None:
        self.recorded: list[tuple[int, str]] = []

    async def record(self, stock_id, viewer, day):
        self.recorded.append((stock_id, viewer))
        return True

    async def take(self):
        return {}


DEVICE = "0123456789abcdef0123456789abcdef"


def test_opening_a_chart_counts_a_view_by_device_but_not_paging_or_anonymous_calls(tmp_path):
    from signals.services.view_service import device_viewer_key

    views = RecordingViews()
    stored = _weekdays(date(2025, 1, 1), date(2026, 11, 18))[-450:]
    with _client(tmp_path, FakeToss([]), stored, views=views) as client:
        client.get("/v1/symbols/005930/chart", headers={"X-Device-Id": DEVICE})
        client.get("/v1/symbols/005930/chart", params={"before": "2026-03-02"}, headers={"X-Device-Id": DEVICE})
        client.get("/v1/symbols/005930/chart")  # 로그인도 기기 ID도 없음 (직접 호출)
        client.get("/v1/symbols/005930/chart", headers={"X-Device-Id": "not-a-device-id"})  # 모양이 틀린 기기 ID

    assert len(views.recorded) == 1
    stock_id, viewer = views.recorded[0]
    assert viewer == device_viewer_key(DEVICE)


def test_a_signed_in_member_is_counted_by_member_not_by_device(tmp_path):
    from tests.test_accounts import FakeGoogle, _signup

    views = RecordingViews()
    with _client(
        tmp_path, FakeToss(_weekdays(date(2026, 1, 1), date(2026, 11, 19))), views=views, identity=FakeGoogle()
    ) as client:
        token = client.post("/v1/accounts/signup", json=_signup()).json()["token"]
        client.get("/v1/symbols/005930/chart", headers={"Authorization": f"Bearer {token}", "X-Device-Id": DEVICE})
        client.get("/v1/symbols/005930/chart", headers={"Authorization": "Bearer expired-token", "X-Device-Id": DEVICE})

    from signals.services.view_service import device_viewer_key

    member_viewer, expired_viewer = views.recorded[0][1], views.recorded[1][1]
    assert member_viewer != device_viewer_key(DEVICE)
    assert expired_viewer == device_viewer_key(DEVICE)  # 만료된 토큰이면 기기 ID로
