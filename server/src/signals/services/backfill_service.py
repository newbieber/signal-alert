"""일봉 백필: 비어 있는 과거 5년치를 채운다 (ADR-0023).

종목마다 이렇게 한다.

1. `candle_backfills`에 완료 기록이 있으면 토스에 묻지 않고 건너뛴다.
2. 저장된 가장 오래된 거래일부터 과거로 쪽(200봉)씩 받는다. 진행 위치는 따로 적지 않는다.
   아무것도 없으면 최신 쪽부터 받고, 마감 전 봉은 뺀다.
3. 쪽 하나는 한 트랜잭션으로 넣는다(upsert). 토스 before는 inclusive라 경계 봉이 겹치지만 덮어쓴다.
4. 5년 전에 닿거나 토스가 더 없다고 하면(빈 쪽, nextBefore 없음) 완료 기록을 남긴다.

429는 Retry-After만큼 기다렸다 다시 요청한다. RETRY_LIMIT번 다시 해도 걸리면 **실행 전체를 멈춘다**.
한도가 종목마다가 아니라 캔들 API 전체에 걸려서, 다음 종목으로 넘어가도 또 걸리기 때문이다 (사용자 결정 2026-11-19).
멈춰도 잃는 것은 없다. 넣은 쪽은 커밋됐고 완료 기록은 없으니, 다음 실행이 그 종목의 가장 오래된 거래일부터 이어 받는다.
그 밖의 실패(그 종목만의 400 등)는 그 종목만 실패로 적고 다음 종목으로 넘어간다.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, time

from signals.domain.checking.market import NEW_YORK, SEOUL, completed_candles, last_completed_session_date, market_of
from signals.domain.stocks.listing import StoredStock
from signals.services.ports import (
    CandlePage,
    CandleRepositoryFactory,
    MarketDataError,
    MarketDataSource,
    RateLimited,
)

DAILY = "1d"
YEARS = 5
RETRY_LIMIT = 3
# Retry-After가 없을 때 기다릴 초. 다시 할 때마다 늘린다.
FALLBACK_WAITS = (1.0, 2.0, 5.0)
# 출처가 터무니없이 긴 값을 줘도 이만큼만 기다리고 다시 해 본다.
MAX_WAIT = 60.0


@dataclass
class BackfillReport:
    completed: int = 0  # 이번에 끝난 종목
    skipped: int = 0  # 이미 끝나 있던 종목
    failed: int = 0  # 429가 아닌 실패로 넘어간 종목
    requests: int = 0  # 토스에 보낸 요청 (다시 한 것 포함)
    candles: int = 0  # 넣은 봉 (경계 겹침 포함)
    stopped: bool = False  # 429가 계속돼 실행 전체를 멈췄으면 True


class _Stop(Exception):
    pass


def years_before(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 2월 29일
        return day.replace(year=day.year - years, day=28)


def _market_midnight(day: date, market: str) -> datetime:
    """그 시장 시간대의 그날 0시. 토스 일봉 시각이 이 모양이다 (2026-03-25T00:00:00+09:00)."""
    return datetime.combine(day, time(), tzinfo=SEOUL if market == "KR" else NEW_YORK)


async def backfill_daily(
    stocks: list[StoredStock],
    source: MarketDataSource,
    repositories: CandleRepositoryFactory,
    now: datetime,
    write: Callable[[str], None],
    sleep: Callable[[float], Awaitable[None]],
) -> BackfillReport:
    report = BackfillReport()
    for stock in stocks:
        try:
            await _backfill_one(stock, source, repositories, now, write, sleep, report)
        except _Stop:
            report.stopped = True
            write(f"{stock.symbol}: 429가 계속돼 백필을 멈춤. 다음 실행이 이 종목부터 이어 받는다")
            break
        except MarketDataError as error:
            report.failed += 1
            write(f"{stock.symbol}: 실패, 다음 종목으로 넘어감: {error}")
    return report


async def _backfill_one(
    stock: StoredStock,
    source: MarketDataSource,
    repositories: CandleRepositoryFactory,
    now: datetime,
    write: Callable[[str], None],
    sleep: Callable[[float], Awaitable[None]],
    report: BackfillReport,
) -> None:
    market = market_of(stock.symbol)
    target = years_before(last_completed_session_date(market, now), YEARS)
    async with repositories() as repo:
        if await repo.is_backfilled(stock.id, DAILY):
            report.skipped += 1
            return
        oldest = await repo.oldest_session_date(stock.id)

    before = None if oldest is None else _market_midnight(oldest, market)
    while oldest is None or oldest > target:
        page = await _fetch(source, stock.symbol, before, sleep, report, write)
        candles = completed_candles(page.candles, market, now)
        async with repositories() as repo:
            report.candles += await repo.save_daily(stock.id, market, candles, now)
            await repo.commit()
        if candles:
            oldest = min(candles[0].session_date(market), oldest or candles[0].session_date(market))
        # 더 없음: 빈 쪽, 다음 커서 없음, 또는 커서가 제자리(경계 봉 하나만 계속 오는 경우)
        if not page.candles or page.next_before is None or (before is not None and page.next_before >= before):
            break
        before = page.next_before

    async with repositories() as repo:
        await repo.mark_backfilled(stock.id, DAILY, now)
        await repo.commit()
    report.completed += 1
    write(f"{stock.symbol}: 백필 끝, 가장 오래된 거래일 {oldest}")


async def _fetch(
    source: MarketDataSource,
    symbol: str,
    before: datetime | None,
    sleep: Callable[[float], Awaitable[None]],
    report: BackfillReport,
    write: Callable[[str], None],
) -> CandlePage:
    for attempt in range(RETRY_LIMIT + 1):
        report.requests += 1
        try:
            return await source.fetch_daily_page(symbol, before)
        except RateLimited as error:
            if attempt == RETRY_LIMIT:
                raise _Stop from error
            wait = error.retry_after if error.retry_after is not None else FALLBACK_WAITS[attempt]
            wait = min(wait, MAX_WAIT)
            write(f"{symbol}: 429, {wait:g}초 뒤 다시 ({attempt + 1}/{RETRY_LIMIT})")
            await sleep(wait)
    raise AssertionError("unreachable")
