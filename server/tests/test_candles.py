"""저장한 일봉(daily_candles)과 백필 완료 기록(candle_backfills) 저장소 (ADR-0023).

모든 테스트를 SQLite와 MySQL 양쪽에 돌린다. upsert 문장이 DB마다 다르기 때문이다 (tests/databases.py).
"""

import asyncio
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import func, select

from signals.adapters.db.candle_repo import SqlAlchemyStoredDaily, candle_repositories
from signals.adapters.db.tables import DailyCandleRow, StockRow
from signals.core.database import make_session_factory
from signals.domain.checking.market import Candle
from signals.services.ports import MarketDataError
from tests.databases import database_urls, fresh_engine

NOW = datetime(2026, 11, 19, 7, 0, tzinfo=UTC)
LATER = NOW + timedelta(days=1)
SEOUL = timedelta(hours=9)


def _candle(day: date, close: float = 72000.0, volume: int = 3521000) -> Candle:
    # 토스는 일봉 시각을 그 시장의 자정으로 준다 (2026-03-25T00:00:00+09:00). UTC로는 전날 15:00이다.
    midnight_utc = datetime(day.year, day.month, day.day, tzinfo=UTC) - SEOUL
    return Candle(midnight_utc, 71600.0, 72300.0, 71500.0, close, volume, "KRW")


def _run(url: str, scenario):
    async def go():
        engine = await fresh_engine(url)
        factory = make_session_factory(engine)
        async with factory() as session:
            session.add_all(
                StockRow(
                    symbol=symbol,
                    name=symbol,
                    market="KR",
                    exchange="KOSPI",
                    security_type="STOCK",
                    is_common_share=True,
                    isin_code=f"KR7{symbol}003",
                    is_listed=True,
                    updated_at=NOW,
                )
                for symbol in ("005930", "000660")
            )
            await session.commit()
            ids = {row.symbol: row.id for row in await session.scalars(select(StockRow))}
        try:
            return await scenario(candle_repositories(factory), factory, ids)
        finally:
            await engine.dispose()

    return asyncio.run(go())


async def _rows(factory, stock_id: int) -> list[DailyCandleRow]:
    async with factory() as session:
        query = select(DailyCandleRow).where(DailyCandleRow.stock_id == stock_id).order_by(DailyCandleRow.session_date)
        return list(await session.scalars(query))


@pytest.mark.parametrize("url", database_urls())
def test_candles_are_stored_by_the_market_session_date_with_exact_prices(url):
    async def scenario(candles, factory, ids):
        async with candles() as repo:
            saved = await repo.save_daily(
                ids["005930"], "KR", [_candle(date(2026, 3, 24)), _candle(date(2026, 3, 25))], NOW
            )
            await repo.commit()
        return saved, await _rows(factory, ids["005930"])

    saved, rows = _run(url, scenario)

    assert saved == 2
    # UTC로는 전날 15:00이지만 키는 서울 기준 거래일이다.
    assert [row.session_date for row in rows] == [date(2026, 3, 24), date(2026, 3, 25)]
    assert rows[1].close == Decimal("72000")
    assert rows[1].volume == 3521000
    assert rows[1].updated_at == NOW


@pytest.mark.parametrize("url", database_urls())
def test_saving_the_same_day_again_overwrites_it_instead_of_adding_a_row(url):
    async def scenario(candles, factory, ids):
        day = date(2026, 3, 25)
        async with candles() as repo:
            await repo.save_daily(ids["005930"], "KR", [_candle(day, close=72000.0)], NOW)
            await repo.commit()
        async with candles() as repo:
            # 수정주가처럼 같은 날 값이 바뀌어 다시 온 경우
            await repo.save_daily(ids["005930"], "KR", [_candle(day, close=36000.5, volume=7042000)], LATER)
            await repo.commit()
        return await _rows(factory, ids["005930"])

    rows = _run(url, scenario)

    assert len(rows) == 1
    assert rows[0].close == Decimal("36000.5")
    assert rows[0].volume == 7042000
    assert rows[0].updated_at == LATER


@pytest.mark.parametrize("url", database_urls())
def test_overlapping_pages_leave_no_duplicates(url):
    """토스 before는 inclusive라 다음 쪽의 첫 봉이 앞 쪽의 마지막 봉과 같다."""

    async def scenario(candles, factory, ids):
        newer = [_candle(date(2026, 3, d)) for d in (23, 24, 25)]
        older = [_candle(date(2026, 3, d)) for d in (19, 20, 23)]
        async with candles() as repo:
            await repo.save_daily(ids["005930"], "KR", newer, NOW)
            await repo.commit()
            await repo.save_daily(ids["005930"], "KR", older, NOW)
            await repo.commit()
            oldest = await repo.oldest_session_date(ids["005930"])
            newest = await repo.newest_session_date(ids["005930"])
        return oldest, newest, await _rows(factory, ids["005930"])

    oldest, newest, rows = _run(url, scenario)

    assert len(rows) == 5
    assert (oldest, newest) == (date(2026, 3, 19), date(2026, 3, 25))


@pytest.mark.parametrize("url", database_urls())
def test_oldest_session_date_is_per_stock_and_empty_when_nothing_is_stored(url):
    async def scenario(candles, factory, ids):
        async with candles() as repo:
            before = await repo.oldest_session_date(ids["005930"])
            await repo.save_daily(ids["000660"], "KR", [_candle(date(2026, 3, 25))], NOW)
            assert await repo.save_daily(ids["005930"], "KR", [], NOW) == 0
            await repo.commit()
            return before, await repo.oldest_session_date(ids["005930"]), await repo.oldest_session_date(ids["000660"])

    assert _run(url, scenario) == (None, None, date(2026, 3, 25))


@pytest.mark.parametrize("url", database_urls())
def test_backfill_mark_is_per_stock_and_interval_and_can_be_written_twice(url):
    async def scenario(candles, factory, ids):
        async with candles() as repo:
            first = await repo.is_backfilled(ids["005930"], "1d")
            await repo.mark_backfilled(ids["005930"], "1d", NOW)
            await repo.mark_backfilled(ids["005930"], "1d", LATER)
            await repo.commit()
        async with candles() as repo:
            return (
                first,
                await repo.is_backfilled(ids["005930"], "1d"),
                await repo.is_backfilled(ids["005930"], "1m"),
                await repo.is_backfilled(ids["000660"], "1d"),
            )

    assert _run(url, scenario) == (False, True, False, False)


@pytest.mark.parametrize("url", [p for p in database_urls() if p.id == "mysql"])
def test_two_runs_saving_the_same_page_at_once_both_succeed(url):
    """먼저 SELECT로 보고 INSERT하면 둘 다 "없음"을 보고 나중 쪽이 기본키에 막힌다. 한 문장 upsert는 둘 다 성공한다.

    SQLite 메모리 DB는 연결 하나를 같이 써서 동시 실행을 재현할 수 없으므로 MySQL에서만 돈다.
    """

    async def scenario(candles, factory, ids):
        page = [_candle(date(2026, 1, 1) + timedelta(days=d)) for d in range(200)]

        async def save(at: datetime) -> int:
            async with candles() as repo:
                saved = await repo.save_daily(ids["005930"], "KR", page, at)
                await repo.commit()
                return saved

        results = await asyncio.gather(*(save(NOW + timedelta(seconds=n)) for n in range(4)))
        async with factory() as session:
            count = await session.scalar(select(func.count()).select_from(DailyCandleRow))
        return results, count

    results, count = _run(url, scenario)

    assert results == [200, 200, 200, 200]
    assert count == 200


@pytest.mark.parametrize("url", database_urls())
def test_stored_daily_reads_the_latest_candles_oldest_first_with_the_same_session_date(url):
    async def scenario(candles, factory, ids):
        days = [date(2026, 3, d) for d in (19, 20, 23, 24, 25)]
        async with candles() as repo:
            await repo.save_daily(ids["005930"], "KR", [_candle(day, close=1000.0 + day.day) for day in days], NOW)
            await repo.commit()
        reader = SqlAlchemyStoredDaily(factory)
        latest = await reader.fetch_daily("005930", count=3)
        with pytest.raises(MarketDataError):
            await reader.fetch_daily("000660")
        return latest

    latest = _run(url, scenario)

    assert [c.session_date("KR") for c in latest] == [date(2026, 3, 23), date(2026, 3, 24), date(2026, 3, 25)]
    assert [c.close for c in latest] == [1023.0, 1024.0, 1025.0]
    assert latest[-1].timestamp == datetime(2026, 3, 24, 15, 0, tzinfo=UTC)  # 서울 0시
    assert latest[-1].currency == "KRW"


@pytest.mark.parametrize("url", database_urls())
def test_unfinished_backfills_are_stocks_with_candles_but_no_completion_mark(url):
    async def scenario(candles, factory, ids):
        async with candles() as repo:
            await repo.save_daily(ids["005930"], "KR", [_candle(date(2026, 3, 25))], NOW)
            await repo.save_daily(ids["000660"], "KR", [_candle(date(2026, 3, 25))], NOW)
            await repo.mark_backfilled(ids["000660"], "1d", NOW)
            await repo.commit()
            pending = await repo.unfinished_backfills("1d")
            minute = await repo.unfinished_backfills("1m")
        return [s.symbol for s in pending], sorted(s.symbol for s in minute)

    assert _run(url, scenario) == (["005930"], ["000660", "005930"])


@pytest.mark.parametrize("url", database_urls())
def test_drop_history_before_removes_older_days_and_the_completion_mark_of_that_stock_only(url):
    async def scenario(candles, factory, ids):
        days = [date(2026, 3, d) for d in (19, 20, 23, 24, 25)]
        async with candles() as repo:
            for symbol in ("005930", "000660"):
                await repo.save_daily(ids[symbol], "KR", [_candle(day) for day in days], NOW)
                await repo.mark_backfilled(ids[symbol], "1d", NOW)
            await repo.commit()
        async with candles() as repo:
            dropped = await repo.drop_history_before(ids["005930"], date(2026, 3, 24), "1d")
            await repo.commit()
        async with candles() as repo:
            return (
                dropped,
                [row.session_date for row in await _rows(factory, ids["005930"])],
                await repo.is_backfilled(ids["005930"], "1d"),
                len(await _rows(factory, ids["000660"])),
                await repo.is_backfilled(ids["000660"], "1d"),
                await repo.daily_close(ids["005930"], date(2026, 3, 25)),
                await repo.daily_close(ids["005930"], date(2026, 3, 19)),
            )

    dropped, kept, done, other_rows, other_done, close, gone = _run(url, scenario)

    assert dropped == 3
    assert kept == [date(2026, 3, 24), date(2026, 3, 25)]
    assert done is False
    assert (other_rows, other_done) == (5, True)  # 다른 종목은 그대로
    assert close == Decimal("72000") and gone is None
