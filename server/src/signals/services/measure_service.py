"""종목마다 일봉을 받아 개발용 측정을 돌리고 표를 찍는다. 알림은 보내지 않는다.

측정 자체는 domain/checking/measure.py가 한다. 여기는 시세를 받아 넘기고 줄을 모으기만 한다.
"""

from collections.abc import Callable
from datetime import datetime

from sqlalchemy.ext.asyncio import async_sessionmaker

from signals.domain.checking.catalog import ready_systems
from signals.domain.checking.market import SEOUL, completed_candles, market_of
from signals.domain.checking.measure import DEFAULT_HORIZONS, measure, table_lines
from signals.domain.checking.system import System
from signals.repositories.base import MarketDataError, MarketDataSource
from signals.repositories.symbol_repo import SqlAlchemySymbolRepository
from signals.services.schedule import log


async def run_measure(
    symbols: tuple[str, ...],
    now: datetime,
    write: Callable[[str], None],
    source: MarketDataSource,
    horizons: tuple[int, ...] = DEFAULT_HORIZONS,
    systems: tuple[System, ...] | None = None,
) -> list[str]:
    recorded: list[str] = []

    def emit(message: str) -> None:
        recorded.append(message)
        write(message)

    chosen = ready_systems() if systems is None else systems
    for symbol in symbols:
        try:
            candles = await source.fetch_daily(symbol)
        except MarketDataError as error:
            emit(f"{symbol} 시세 실패: {error}")
            continue
        finished = completed_candles(candles, market_of(symbol), now)
        for system in chosen:
            for line in table_lines(measure(system, symbol, finished, horizons)):
                emit(line)
    return recorded


async def execute_measure(
    session_factory: async_sessionmaker,
    source: MarketDataSource,
    horizons: tuple[int, ...] = DEFAULT_HORIZONS,
) -> list[str]:
    async with session_factory() as session:
        symbols = await SqlAlchemySymbolRepository(session).list_codes()
    if not symbols:
        message = "종목이 없습니다."
        log(message)
        return [message]
    return await run_measure(symbols, datetime.now(SEOUL), log, source, horizons)
