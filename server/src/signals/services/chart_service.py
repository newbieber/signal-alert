"""종목 차트 (`GET /v1/symbols/{symbol}/chart`, ADR-0023). 지표와 켜진 날은 4단계에서 `method`로 붙인다.

차트는 저장한 일봉(daily_candles)만 읽고, 과거는 before로 쪽 단위로 더 읽는다 (거래소 차트와 같은 방식).
예외는 하나다. **처음 여는 종목**(저장한 일봉이 없음)이면 그 요청 안에서 토스를 한 번만 불러 최신 쪽을 저장하고 보여 준다.
사용자 결정 (2026-11-19): "처음 열 때 바로 보여야 하니까." 5년치(7번)를 요청 안에서 받지 않는다.
토스 한도는 매일 검사·백필과 같이 쓰고, 사용자는 화면 앞에서 기다리기 때문이다. 그 아래 과거는 다음 백필이 채운다
(`unfinished_backfills`: 봉은 있는데 완료 기록이 없는 종목).

처음 여는 종목에서 토스가 실패하면(429 포함) 기다렸다 다시 하지 않고 바로 ChartUnavailable을 낸다. 사용자가 기다리는 요청이다.
토스를 기다리는 동안 DB 세션을 붙잡지 않는다 (ADR-0020): 읽기, 토스, 쓰기를 각각 짧은 세션으로 한다.
"""

from datetime import date, datetime

from signals.domain.checking.market import completed_candles, market_of
from signals.domain.stocks.chart import ChartPage
from signals.domain.stocks.listing import StoredStock
from signals.services.ports import (
    CandleRepositoryFactory,
    MarketDataError,
    MarketDataSource,
    StockRepositoryFactory,
)

DAILY = "1d"
PAGE_SIZE = 200
MAX_PAGE_SIZE = 1000


class StockNotFound(Exception):
    pass


class ChartUnavailable(Exception):
    """처음 여는 종목인데 시세를 받지 못했다. 저장한 일봉도 없어 보여 줄 것이 없다."""


async def daily_chart(
    symbol: str,
    before: date | None,
    limit: int,
    stocks: StockRepositoryFactory,
    candles: CandleRepositoryFactory,
    source: MarketDataSource,
    now: datetime,
) -> tuple[StoredStock, ChartPage]:
    async with stocks() as repository:
        stock = await repository.stock_by_symbol(symbol)
    if stock is None:
        raise StockNotFound(symbol)

    page = await _read(stock, before, limit, candles)
    if before is None and not page.bars:
        await _first_open(stock, source, candles, now)
        page = await _read(stock, before, limit, candles)
    return stock, page


async def _read(stock: StoredStock, before: date | None, limit: int, candles: CandleRepositoryFactory) -> ChartPage:
    async with candles() as repo:
        bars, has_more = await repo.daily_page(stock.id, before, limit)
        backfilled = await repo.is_backfilled(stock.id, DAILY)
    next_before = bars[0].session_date if bars and has_more else None
    return ChartPage(bars, next_before, backfilled)


async def _first_open(
    stock: StoredStock, source: MarketDataSource, candles: CandleRepositoryFactory, now: datetime
) -> None:
    market = market_of(stock.symbol)
    try:
        fetched = await source.fetch_daily_page(stock.symbol, None)
    except MarketDataError as error:
        raise ChartUnavailable(str(error)) from error
    finished = completed_candles(fetched.candles, market, now)
    async with candles() as repo:
        await repo.save_daily(stock.id, market, finished, now)
        await repo.commit()
