"""일봉을 토스에서 받아 daily_candles에 쌓는다: 과거를 채우는 백필과, 최신을 따라가는 매일 수집 (ADR-0023).

둘 다 최신 쪽에서 과거로 200봉씩 받는다(토스 before는 inclusive). 지키는 전제는 하나다.
**저장된 가장 오래된 거래일부터 가장 최신 거래일까지는 빈 날이 없다.** 백필의 이어 받기가 이 전제에 기댄다.

백필 (`backfill_daily`), 종목마다:

1. `candle_backfills`에 완료 기록이 있으면 토스에 묻지 않고 건너뛴다.
2. 저장된 가장 오래된 거래일부터 과거로 받는다. 진행 위치는 따로 적지 않는다. 아무것도 없으면 최신 쪽부터.
3. 쪽 하나를 한 트랜잭션으로 넣는다. 덩어리의 바깥(과거)에 이어 붙이므로 쪽마다 커밋해도 구멍이 생기지 않는다.
4. 5년 전에 닿거나 토스가 더 없다고 하면(빈 쪽, nextBefore 없음) 완료 기록을 남긴다.

매일 수집 (`collect_daily`), 종목마다:

1. 최신 쪽부터 받아, 받은 쪽이 저장된 **가장 최신** 거래일과 겹치면 멈춘다 (사용자 결정 2026-11-19).
   평소엔 1쪽. 서버가 200거래일 넘게 꺼져 있었으면 여러 쪽을 받아 그 사이를 채운다.
   "무조건 1쪽"이면 그 사이가 비고, 완료 기록이 있는 종목은 백필도 건너뛰어 영영 비어 있게 된다.
2. 받은 쪽들을 **모아서 한 트랜잭션으로** 넣는다. 최신 쪽만 먼저 커밋하고 끊기면, 가장 최신 거래일이 오늘이 되어
   다음 수집이 1쪽에서 멈추고 그 아래 구멍을 아무도 모른다. 덩어리 안쪽을 메우는 일이라 전부 아니면 전무다.
3. 저장된 것이 없으면 최신 1쪽만 받는다. 그 아래 과거는 백필이 맡는다.
4. 겹치는 봉(저장된 가장 최신 거래일)의 종가를 새로 받은 값과 비교한다. 다르면 토스가 분할·배당으로 과거를 다시 보정한 것이다.
   새 기준 최신 쪽을 넣으면서 같은 트랜잭션에서 그보다 과거의 봉과 백필 완료 기록을 지운다. 다음 백필이 새 기준으로 다시 채운다.
   보정값만 저장하는 방식(원본 + 계수가 아님)을 고른 이유는 ADR-0023 (사용자 결정 2026-11-19).

둘 다 마감 전 봉은 넣지 않는다. 429는 Retry-After만큼 기다렸다 다시 요청하고, RETRY_LIMIT번 다시 해도 걸리면
**실행 전체를 멈춘다**. 한도가 종목마다가 아니라 캔들 API 전체에 걸려서 다음 종목으로 넘어가도 또 걸리기 때문이다
(사용자 결정 2026-11-19). 그 밖의 실패(그 종목만의 400 등)는 그 종목만 실패로 적고 다음 종목으로 넘어간다.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal

from signals.domain.checking.market import (
    NEW_YORK,
    SEOUL,
    Candle,
    completed_candles,
    last_completed_session_date,
    market_of,
)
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
# 겹치는 봉의 종가가 이 비율보다 많이 다르면 보정(분할·배당)이 생긴 것으로 본다. 0.01%면 소수 6자리 반올림은 넘기고 배당 보정까지 잡는다.
# 사용자 결정 (2026-11-19): 배당까지 잡는다. "켜진 날이 달라지면 안 되니까." 배당 철마다 다시 받는 백필(하루 약 60번)을 감수한다.
ADJUSTMENT_TOLERANCE = Decimal("0.0001")

Sleep = Callable[[float], Awaitable[None]]
Write = Callable[[str], None]


@dataclass
class CandleReport:
    completed: int = 0  # 이번에 끝난 종목 (백필은 완료 기록을 남긴 종목, 수집은 최신까지 맞춘 종목)
    skipped: int = 0  # 백필: 이미 끝나 있던 종목
    failed: int = 0  # 429가 아닌 실패로 넘어간 종목
    requests: int = 0  # 토스에 보낸 요청 (다시 한 것 포함)
    candles: int = 0  # 넣은 봉 (경계 겹침 포함)
    stopped: bool = False  # 429가 계속돼 실행 전체를 멈췄으면 True
    adjusted: list[str] = field(default_factory=list)  # 매일 수집: 보정(분할·배당)을 알아채 과거를 지운 종목
    # 끝내지 못한 종목: 실패한 종목과, 429로 멈춰 손대지 못한 종목. 매일 검사는 이 종목을 판정하지 않는다.
    unfinished: list[str] = field(default_factory=list)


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


def _no_more(page: CandlePage, before: datetime | None) -> bool:
    """빈 쪽, 다음 커서 없음, 또는 커서가 제자리(같은 쪽을 계속 요청하는 무한 반복 막기)."""
    return not page.candles or page.next_before is None or (before is not None and page.next_before >= before)


async def backfill_daily(
    stocks: list[StoredStock],
    source: MarketDataSource,
    repositories: CandleRepositoryFactory,
    now: datetime,
    write: Write,
    sleep: Sleep,
) -> CandleReport:
    async def one(stock: StoredStock, report: CandleReport) -> None:
        await _backfill_one(stock, source, repositories, now, write, sleep, report)

    return await _each(stocks, one, write)


async def collect_daily(
    stocks: list[StoredStock],
    source: MarketDataSource,
    repositories: CandleRepositoryFactory,
    now: datetime,
    write: Write,
    sleep: Sleep,
) -> CandleReport:
    async def one(stock: StoredStock, report: CandleReport) -> None:
        await _collect_one(stock, source, repositories, now, write, sleep, report)

    return await _each(stocks, one, write)


async def _each(
    stocks: list[StoredStock], one: Callable[[StoredStock, CandleReport], Awaitable[None]], write: Write
) -> CandleReport:
    report = CandleReport()
    for index, stock in enumerate(stocks):
        try:
            await one(stock, report)
        except _Stop:
            report.stopped = True
            report.unfinished += [left.symbol for left in stocks[index:]]
            write(f"{stock.symbol}: 429가 계속돼 멈춤. 다음 실행이 이 종목부터 이어 받는다")
            break
        except MarketDataError as error:
            report.failed += 1
            report.unfinished.append(stock.symbol)
            write(f"{stock.symbol}: 실패, 다음 종목으로 넘어감: {error}")
    return report


async def _backfill_one(
    stock: StoredStock,
    source: MarketDataSource,
    repositories: CandleRepositoryFactory,
    now: datetime,
    write: Write,
    sleep: Sleep,
    report: CandleReport,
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
        if _no_more(page, before):
            break
        before = page.next_before

    async with repositories() as repo:
        await repo.mark_backfilled(stock.id, DAILY, now)
        await repo.commit()
    report.completed += 1
    write(f"{stock.symbol}: 백필 끝, 가장 오래된 거래일 {oldest}")


async def _collect_one(
    stock: StoredStock,
    source: MarketDataSource,
    repositories: CandleRepositoryFactory,
    now: datetime,
    write: Write,
    sleep: Sleep,
    report: CandleReport,
) -> None:
    market = market_of(stock.symbol)
    async with repositories() as repo:
        newest = await repo.newest_session_date(stock.id)
        stored_close = None if newest is None else await repo.daily_close(stock.id, newest)

    gathered: list[Candle] = []
    before: datetime | None = None
    pages = 0
    while True:
        page = await _fetch(source, stock.symbol, before, sleep, report, write)
        pages += 1
        gathered += page.candles
        reached = newest is None or (page.candles and min(c.session_date(market) for c in page.candles) <= newest)
        if reached or _no_more(page, before):
            break
        before = page.next_before

    candles = completed_candles(gathered, market, now)
    overlap = next((c for c in candles if c.session_date(market) == newest), None)
    adjusted = overlap is not None and stored_close is not None and was_adjusted(stored_close, overlap.close)
    async with repositories() as repo:
        report.candles += await repo.save_daily(stock.id, market, candles, now)
        if adjusted:
            # 토스가 과거를 다시 보정했다. 저장한 과거는 옛 기준이라 새 기준 최신 쪽과 같은 트랜잭션에서 지운다.
            dropped = await repo.drop_history_before(stock.id, candles[0].session_date(market), DAILY)
        await repo.commit()
    report.completed += 1
    if adjusted:
        report.adjusted.append(stock.symbol)
        write(
            f"{stock.symbol}: {newest} 종가가 {stored_close} → {overlap.close:g}로 바뀜(분할·배당 보정). "
            f"옛 기준 과거 {dropped}봉을 지움. 다음 --backfill이 새 기준으로 다시 채운다"
        )
    if pages > 1:
        write(f"{stock.symbol}: {pages}쪽을 받아 {newest} 이후 빈 날을 채움")


def was_adjusted(stored_close: Decimal, fetched_close: float) -> bool:
    """같은 거래일 종가가 저장한 값과 새로 받은 값에서 ADJUSTMENT_TOLERANCE보다 많이 다르면 True.

    끝난 봉의 종가는 실제로는 바뀌지 않는다. 바뀌었다면 출처가 과거를 다시 보정한 것이다 (ADR-0023 수정주가).
    """
    if stored_close == 0:
        return fetched_close != 0
    return abs(Decimal(str(fetched_close)) - stored_close) / abs(stored_close) > ADJUSTMENT_TOLERANCE


async def _fetch(
    source: MarketDataSource,
    symbol: str,
    before: datetime | None,
    sleep: Sleep,
    report: CandleReport,
    write: Write,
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


async def refresh_daily(
    symbols: list[str],
    find_stock: Callable[[str], Awaitable[StoredStock | None]],
    source: MarketDataSource,
    repositories: CandleRepositoryFactory,
    now: datetime,
    write: Write,
    sleep: Sleep,
) -> set[str]:
    """매일 검사 앞단계. 그 종목들의 일봉을 수집하고, 저장한 일봉이 토스만큼 최신이 된 종목을 돌려준다.

    여기 없는 종목은 판정하지 않고 시세 실패로 본다. "DB의 마지막 날짜가 판정할 거래일보다 이전이면 실패"로
    판단하지 않는 이유: 거래일은 평일로만 계산해서(공휴일 달력 없음) 공휴일마다 실패가 난다.
    수집이 성공했다면 DB는 토스가 가진 만큼은 최신이다.
    """
    stocks: list[StoredStock] = []
    for symbol in symbols:
        stock = await find_stock(symbol)
        if stock is None:
            write(f"{symbol}: 종목 목록에 없어 일봉을 수집하지 못함")
            continue
        stocks.append(stock)
    report = await collect_daily(stocks, source, repositories, now, write, sleep)
    return {stock.symbol for stock in stocks} - set(report.unfinished)
