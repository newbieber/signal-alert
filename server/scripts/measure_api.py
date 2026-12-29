"""API 응답 시간을 잰다 (ADR-0034의 서버 목표를 확인하는 개발용 도구).

`uv run python scripts/measure_api.py`

임시 SQLite 파일에 종목 4,000개와 종목 20개의 일봉 5년치(1,300개씩)를 넣고, 서버를 같은 프로세스에서 불러
엔드포인트마다 중앙값(p50)과 느린 쪽 5%(p95)를 출력한다. 시세 API는 부르지 않는다.

여기서 나온 값은 네트워크와 MySQL을 뺀 서버 처리 시간이다. 운영 환경의 값이 아니므로, 고치기 전후를 비교하거나
목표에서 크게 벗어났는지 보는 데만 쓴다.
"""

import asyncio
import statistics
import tempfile
import time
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

NOW = datetime(2026, 12, 28, tzinfo=UTC)
STOCK_COUNT = 4000
CHARTED = 20
CANDLES = 1300  # 5년치 거래일
ROUNDS = 200
WARMUP = 20


class NoMarketData:
    """측정 중에 시세를 부르면 숫자가 달라진다. 부르면 바로 알 수 있게 실패한다."""

    async def fetch_daily_page(self, symbol, before, count=200):
        raise AssertionError(f"측정 중에 시세를 불렀습니다: {symbol}")


def _weekdays(count: int, last: date) -> list[date]:
    days: list[date] = []
    day = last
    while len(days) < count:
        if day.weekday() < 5:
            days.append(day)
        day -= timedelta(days=1)
    return days[::-1]


def _candle(day: date) -> Candle:
    at = datetime(day.year, day.month, day.day, tzinfo=UTC) - timedelta(hours=9)
    return Candle(at, 71600.0, 72300.0, 71500.0, 72000.0, 3521000, "KRW")


async def _seed(url: str) -> None:
    engine = make_engine(url)
    await create_tables(engine)
    factory = make_session_factory(engine)
    stocks = [
        ListedStock(f"{900000 + i:06d}", f"가상종목{i:04d}", "KOSPI", "STOCK", True, f"KR7{900000 + i:06d}000")
        for i in range(STOCK_COUNT)
    ]
    async with stock_repositories(factory)() as repo:
        await repo.sync_exchange("KOSPI", stocks, NOW)
        await repo.commit()
        ids = [(await repo.stock_by_symbol(stock.symbol)).id for stock in stocks[:CHARTED]]
    candles = [_candle(day) for day in _weekdays(CANDLES, NOW.date())]
    async with candle_repositories(factory)() as repo:
        for stock_id in ids:
            await repo.save_daily(stock_id, "KR", candles, NOW)
        await repo.commit()
    await engine.dispose()


def _measure(client: TestClient, path: str) -> tuple[float, float]:
    for _ in range(WARMUP):
        assert client.get(path).status_code == 200, path
    times = []
    for _ in range(ROUNDS):
        started = time.perf_counter()
        client.get(path)
        times.append((time.perf_counter() - started) * 1000)
    return statistics.median(times), statistics.quantiles(times, n=20)[18]


def main() -> None:
    with tempfile.TemporaryDirectory() as folder:
        url = "sqlite+aiosqlite:///" + (Path(folder) / "measure.db").as_posix()
        asyncio.run(_seed(url))
        settings = Settings(
            slack_webhook_url="https://example.invalid",
            tossinvest_client_id="id",
            tossinvest_client_secret="secret",
            database_url=url,
        )
        paths = [
            ("상태 확인", "/"),
            ("종목 검색", "/v1/symbols?q=가상종목1"),
            ("차트 200개", "/v1/symbols/900000/chart"),
            ("차트 1000개", "/v1/symbols/900000/chart?limit=1000"),
            ("매매법 선언", "/v1/methods"),
        ]
        print(
            f"종목 {STOCK_COUNT}개, 일봉 {CHARTED}종목 × {CANDLES}개, 엔드포인트마다 {ROUNDS}번 (SQLite, 같은 프로세스)"
        )
        print(f"{'엔드포인트':<12} {'p50':>8} {'p95':>8}")
        with TestClient(create_app(settings, market_data=NoMarketData())) as client:
            for name, path in paths:
                p50, p95 = _measure(client, path)
                print(f"{name:<12} {p50:>6.1f}ms {p95:>6.1f}ms")


if __name__ == "__main__":
    main()
