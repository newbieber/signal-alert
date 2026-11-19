"""일봉 백필과 매일 수집 (ADR-0023). 가짜 토스는 실제 API처럼 before 이하(inclusive)를 최신순 200봉씩 주고, 마지막 쪽이면 nextBefore가 없다."""

import asyncio
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from signals.adapters.db.candle_repo import candle_repositories
from signals.adapters.db.tables import CandleBackfillRow, DailyCandleRow, StockRow
from signals.core.database import make_session_factory
from signals.domain.checking.market import Candle
from signals.domain.stocks.listing import StoredStock
from signals.services.candle_service import (
    FALLBACK_WAITS,
    RETRY_LIMIT,
    backfill_daily,
    collect_daily,
    refresh_daily,
    was_adjusted,
)
from signals.services.ports import CandlePage, MarketDataError, RateLimited
from tests.databases import SQLITE_URL, fresh_engine

# 서울 12:00. 11-18은 끝났고 11-19 봉은 장중이다.
NOW = datetime(2026, 11, 19, 3, 0, tzinfo=UTC)
LAST_DONE = date(2026, 11, 18)
FIVE_YEARS_AGO = date(2021, 11, 18)


def _weekdays(first: date, last: date) -> list[date]:
    days, day = [], first
    while day <= last:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(days=1)
    return days


def _candle(day: date) -> Candle:
    # 토스 일봉 시각은 서울 자정이다. UTC로는 전날 15:00.
    at = datetime(day.year, day.month, day.day, tzinfo=UTC) - timedelta(hours=9)
    return Candle(at, 100.0, 110.0, 90.0, 105.0, 1000, "KRW")


class FakeToss:
    def __init__(self, histories: dict[str, list[date]], errors: dict[str, list[Exception]] | None = None) -> None:
        self._histories = {symbol: [_candle(day) for day in days] for symbol, days in histories.items()}
        self._errors = errors or {}
        self.calls: list[tuple[str, datetime | None]] = []

    async def fetch_daily_page(self, symbol: str, before: datetime | None, count: int = 200) -> CandlePage:
        self.calls.append((symbol, before))
        queued = self._errors.get(symbol)
        if queued:
            raise queued.pop(0)
        history = self._histories[symbol]
        eligible = [c for c in history if before is None or c.timestamp <= before]
        page = eligible[-count:]
        reached_listing = len(eligible) <= count
        return CandlePage(page, None if reached_listing or not page else page[0].timestamp)


def _run(scenario, symbols=("005930",)):
    async def go():
        engine = await fresh_engine(SQLITE_URL)
        factory = make_session_factory(engine)
        async with factory() as session:
            for symbol in symbols:
                session.add(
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
                )
            await session.commit()
            stocks = [
                StoredStock(row.id, row.symbol, row.name, row.is_listed)
                for row in await session.scalars(select(StockRow).order_by(StockRow.id))
            ]

        async def counts():
            async with factory() as session:
                dates = list(
                    await session.scalars(select(DailyCandleRow.session_date).order_by(DailyCandleRow.session_date))
                )
                marks = await session.scalar(select(func.count()).select_from(CandleBackfillRow))
            return dates, marks

        try:
            return await scenario(stocks, candle_repositories(factory), counts)
        finally:
            await engine.dispose()

    return asyncio.run(go())


def _backfill(stocks, source, repos, lines=None, waits=None):
    async def sleep(seconds):
        if waits is not None:
            waits.append(seconds)

    return backfill_daily(stocks, source, repos, NOW, (lines if lines is not None else []).append, sleep)


def test_old_stock_stops_after_reaching_five_years_and_leaves_no_gap():
    history = _weekdays(date(2015, 1, 1), date(2026, 11, 19))
    source = FakeToss({"005930": history})

    async def scenario(stocks, repos, counts):
        report = await _backfill(stocks, source, repos)
        return report, await counts()

    report, (dates, marks) = _run(scenario)

    assert report.completed == 1 and not report.stopped
    # 5년 ≈ 1,305 평일 → 200봉씩 7쪽. 경계 봉이 겹쳐 쪽마다 1봉씩 덜 늘어난다.
    assert report.requests == 7
    assert dates[-1] == LAST_DONE  # 11-19 장중 봉은 넣지 않는다
    assert dates[0] <= FIVE_YEARS_AGO
    assert dates == [d for d in history if dates[0] <= d <= LAST_DONE]  # 구멍 없음
    assert marks == 1


def test_young_stock_is_marked_done_when_toss_has_nothing_older_and_is_skipped_next_time():
    history = _weekdays(date(2025, 6, 2), date(2026, 11, 19))  # 2025-06 상장
    source = FakeToss({"005930": history})

    async def scenario(stocks, repos, counts):
        first = await _backfill(stocks, source, repos)
        calls_after_first = len(source.calls)
        second = await _backfill(stocks, source, repos)
        return first, second, len(source.calls) - calls_after_first, await counts()

    first, second, extra_calls, (dates, marks) = _run(scenario)

    assert first.completed == 1
    assert dates[0] == date(2025, 6, 2)
    assert (second.skipped, second.requests, extra_calls) == (1, 0, 0)  # 헛요청 없음
    assert marks == 1


def test_429_that_keeps_coming_stops_the_whole_run_and_the_next_run_resumes_from_the_oldest_day():
    history = _weekdays(date(2015, 1, 1), date(2026, 11, 19))
    limited = [RateLimited("429", retry_after=1) for _ in range(RETRY_LIMIT + 1)]

    class LimitedOnFourthPage(FakeToss):
        """1~3쪽은 주고, 4쪽째부터 limited가 빌 때까지 429. 다시 해도 계속 429다."""

        served = 0

        async def fetch_daily_page(self, symbol, before, count=200):
            if self.served == 3 and limited:
                self.calls.append((symbol, before))
                raise limited.pop(0)
            self.served += 1
            return await super().fetch_daily_page(symbol, before, count)

    source = LimitedOnFourthPage({"005930": history, "000660": history})

    async def scenario(stocks, repos, counts):
        lines: list[str] = []
        first = await _backfill(stocks, source, repos, lines)
        after_first = await counts()
        resumed_from = len(source.calls)
        second = await _backfill(stocks, source, repos)
        return first, lines, after_first, source.calls[resumed_from], second, await counts()

    first, lines, (dates_first, marks_first), resume_call, second, (dates, marks) = _run(
        scenario, symbols=("005930", "000660")
    )

    # 실행 전체가 멈춘다: 두 번째 종목(000660)은 부르지도 않는다.
    assert first.stopped and first.completed == 0
    assert {symbol for symbol, _ in source.calls[: first.requests]} == {"005930"}
    assert marks_first == 0
    # 1~3쪽은 커밋돼 남아 있다. 1쪽은 장중 봉을 빼 199봉, 2·3쪽은 경계 봉이 겹쳐 199봉씩 늘어난다.
    assert len(dates_first) == 199 * 3
    assert any("멈춤" in line for line in lines)
    # 다음 실행은 저장된 가장 오래된 거래일(서울 자정)부터 이어 받는다.
    assert resume_call == (
        "005930",
        datetime.combine(dates_first[0], datetime.min.time(), tzinfo=UTC) - timedelta(hours=9),
    )
    assert second.completed == 2 and not second.stopped
    assert marks == 2
    stock_dates = sorted(set(dates))
    assert stock_dates == [d for d in history if stock_dates[0] <= d <= LAST_DONE]  # 이어 붙인 자리에 구멍 없음


def test_429_waits_for_retry_after_and_falls_back_when_it_is_missing():
    history = _weekdays(date(2026, 1, 1), date(2026, 11, 19))
    source = FakeToss({"005930": history}, errors={"005930": [RateLimited("429", retry_after=7), RateLimited("429")]})
    waits: list[float] = []

    async def scenario(stocks, repos, counts):
        return await _backfill(stocks, source, repos, waits=waits)

    report = _run(scenario)

    assert waits == [7, FALLBACK_WAITS[1]]
    assert report.completed == 1 and report.requests == 2 + 2


def test_other_failures_skip_only_that_stock():
    history = _weekdays(date(2026, 1, 1), date(2026, 11, 19))
    source = FakeToss({"005930": history, "000660": history}, errors={"005930": [MarketDataError("HTTP 400")]})

    async def scenario(stocks, repos, counts):
        report = await _backfill(stocks, source, repos)
        return report, (await counts())[1]

    report, marks = _run(scenario, symbols=("005930", "000660"))

    assert (report.failed, report.completed, report.stopped) == (1, 1, False)
    assert marks == 1  # 실패한 종목은 완료로 적지 않는다


def test_a_cursor_that_does_not_move_ends_the_backfill_instead_of_looping():
    class Stuck(FakeToss):
        async def fetch_daily_page(self, symbol, before, count=200):
            self.calls.append((symbol, before))
            if len(self.calls) > 5:
                raise AssertionError("같은 쪽을 계속 요청함")
            candle = _candle(date(2026, 3, 25))
            return CandlePage([candle], candle.timestamp)

    source = Stuck({"005930": []})

    async def scenario(stocks, repos, counts):
        return await _backfill(stocks, source, repos), await counts()

    report, (dates, marks) = _run(scenario)

    assert report.completed == 1
    assert len(source.calls) == 2
    assert (dates, marks) == ([date(2026, 3, 25)], 1)


# ── 매일 수집 ──────────────────────────────────────────────

HISTORY = _weekdays(date(2015, 1, 1), date(2026, 11, 19))


def _collect(stocks, source, repos, lines=None):
    async def sleep(seconds):
        return None

    return collect_daily(stocks, source, repos, NOW, (lines if lines is not None else []).append, sleep)


async def _seed(repos, stock, days):
    async with repos() as repo:
        await repo.save_daily(stock.id, "KR", [_candle(day) for day in days], NOW)
        await repo.commit()


def test_collect_on_a_normal_day_asks_once_and_adds_the_finished_day():
    source = FakeToss({"005930": HISTORY})

    async def scenario(stocks, repos, counts):
        await _seed(repos, stocks[0], [d for d in HISTORY if d <= date(2026, 11, 17)])
        report = await _collect(stocks, source, repos)
        return report, await counts()

    report, (dates, _) = _run(scenario)

    assert (report.requests, report.completed) == (1, 1)
    assert dates[-1] == LAST_DONE  # 11-19 장중 봉은 넣지 않는다


def test_collect_with_nothing_stored_takes_only_the_latest_page():
    """그 아래 과거는 백필이 맡는다."""
    source = FakeToss({"005930": HISTORY})

    async def scenario(stocks, repos, counts):
        report = await _collect(stocks, source, repos)
        return report, await counts()

    report, (dates, marks) = _run(scenario)

    assert report.requests == 1
    assert len(dates) == 199
    assert marks == 0  # 백필 완료로 적지 않는다


def test_collect_after_a_long_outage_pages_back_until_it_meets_the_newest_stored_day():
    """서버가 10개월(약 210거래일) 꺼져 있었다. 최신 1쪽(200봉)만 받으면 10일이 빈다."""
    source = FakeToss({"005930": HISTORY})
    stored_until = HISTORY[HISTORY.index(LAST_DONE) - 210]

    async def scenario(stocks, repos, counts):
        await _seed(repos, stocks[0], [d for d in HISTORY if date(2021, 1, 1) <= d <= stored_until])
        async with repos() as repo:
            await repo.mark_backfilled(stocks[0].id, "1d", NOW)  # 1월에 백필을 끝낸 종목
            await repo.commit()
        lines: list[str] = []
        report = await _collect(stocks, source, repos, lines)
        return report, lines, await counts()

    report, lines, (dates, _) = _run(scenario)

    assert report.requests == 2
    assert dates == [d for d in HISTORY if date(2021, 1, 1) <= d <= LAST_DONE]  # 빈 날 없음
    assert any("2쪽" in line for line in lines)


def test_collect_cut_by_429_saves_nothing_so_the_next_run_still_sees_the_gap():
    """최신 쪽만 먼저 넣고 끊기면 가장 최신 거래일이 오늘이 되어, 다음 수집이 1쪽에서 멈추고 구멍을 모른다."""
    limited = [RateLimited("429", retry_after=1) for _ in range(RETRY_LIMIT + 1)]

    class LimitedOnSecondPage(FakeToss):
        served = 0

        async def fetch_daily_page(self, symbol, before, count=200):
            if self.served == 1 and limited:
                raise limited.pop(0)
            self.served += 1
            return await super().fetch_daily_page(symbol, before, count)

    source = LimitedOnSecondPage({"005930": HISTORY})
    stored_until = HISTORY[HISTORY.index(LAST_DONE) - 210]

    async def scenario(stocks, repos, counts):
        await _seed(repos, stocks[0], [d for d in HISTORY if date(2021, 1, 1) <= d <= stored_until])
        first = await _collect(stocks, source, repos)
        after_first = (await counts())[0]
        second = await _collect(stocks, source, repos)
        return first, after_first, second, await counts()

    first, after_first, second, (dates, _) = _run(scenario)

    assert first.stopped and first.candles == 0
    assert after_first[-1] == stored_until  # 최신 쪽도 넣지 않았다
    assert not second.stopped
    assert dates == [d for d in HISTORY if date(2021, 1, 1) <= d <= LAST_DONE]


def test_refresh_returns_only_stocks_whose_candles_caught_up():
    """429로 멈추면 그 종목과 아직 손대지 못한 종목이 빠진다. 종목 목록에 없는 종목도 빠진다."""
    history = _weekdays(date(2026, 1, 1), date(2026, 11, 19))
    source = FakeToss(
        {"005930": history, "000660": history, "035420": history},
        errors={"000660": [RateLimited("429") for _ in range(RETRY_LIMIT + 1)]},
    )

    async def scenario(stocks, repos, counts):
        found = {stock.symbol: stock for stock in stocks}

        async def find_stock(symbol):
            return found.get(symbol)

        async def sleep(seconds):
            return None

        return await refresh_daily(
            ["005930", "000660", "035420", "999999"], find_stock, source, repos, NOW, lambda _: None, sleep
        )

    fresh = _run(scenario, symbols=("005930", "000660", "035420"))

    assert fresh == {"005930"}


# ── 수정주가 (분할·배당 보정) ──────────────────────────────


def _scaled(day: date, factor: float) -> Candle:
    """옛 기준으로 저장해 둔 봉. 1:50 분할 전이면 가격이 50배다."""
    c = _candle(day)
    return Candle(c.timestamp, c.open * factor, c.high * factor, c.low * factor, c.close * factor, c.volume, c.currency)


def _seed_scaled(repos, stock, days, factor):
    async def go():
        async with repos() as repo:
            await repo.save_daily(stock.id, "KR", [_scaled(day, factor) for day in days], NOW)
            await repo.mark_backfilled(stock.id, "1d", NOW)
            await repo.commit()

    return go()


def test_split_noticed_on_the_overlapping_day_drops_the_old_past_and_backfill_refills_it():
    """1월에 5년치를 받아 두었다(옛 기준, 50배). 그 뒤 1:50 분할 → 토스는 과거 전체를 새 기준으로 준다."""
    source = FakeToss({"005930": HISTORY})
    stored = [d for d in HISTORY if date(2021, 1, 1) <= d <= date(2026, 11, 17)]

    async def scenario(stocks, repos, counts):
        await _seed_scaled(repos, stocks[0], stored, 50)
        lines: list[str] = []
        collected = await _collect(stocks, source, repos, lines)
        after_collect = await counts()
        backfilled = await _backfill(stocks, source, repos)
        async with repos() as repo:
            closes = {await repo.daily_close(stocks[0].id, d) for d in (await counts())[0]}
        return collected, lines, after_collect, backfilled, await counts(), closes

    collected, lines, (dates_after_collect, marks_after_collect), backfilled, (dates, marks), closes = _run(scenario)

    assert collected.adjusted == ["005930"]
    assert any("분할·배당 보정" in line for line in lines)
    # 수집 직후: 새 기준 최신 쪽(199봉)만 남고, 옛 기준 과거와 완료 기록은 지워졌다. 섞인 순간이 없다.
    assert len(dates_after_collect) == 199 and marks_after_collect == 0
    # 백필이 가장 오래된 거래일부터 새 기준으로 다시 채운다.
    assert backfilled.completed == 1 and marks == 1
    assert dates == [d for d in HISTORY if dates[0] <= d <= LAST_DONE]
    assert dates[0] <= FIVE_YEARS_AGO
    assert closes == {Decimal("105")}  # 전부 새 기준


def test_same_close_on_the_overlapping_day_keeps_the_past():
    source = FakeToss({"005930": HISTORY})
    stored = [d for d in HISTORY if date(2021, 1, 1) <= d <= date(2026, 11, 17)]

    async def scenario(stocks, repos, counts):
        await _seed_scaled(repos, stocks[0], stored, 1)
        report = await _collect(stocks, source, repos)
        return report, await counts()

    report, (dates, marks) = _run(scenario)

    assert report.adjusted == []
    assert marks == 1
    assert dates[0] == date(2021, 1, 1)


def test_was_adjusted_ignores_rounding_but_catches_a_split_and_a_dividend():
    assert not was_adjusted(Decimal("105.000001"), 105.0)  # 저장할 때 소수 6자리 반올림
    assert was_adjusted(Decimal("5250"), 105.0)  # 1:50 분할
    assert was_adjusted(Decimal("107.1"), 105.0)  # 배당 약 2% 보정
