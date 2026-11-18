"""종목마다 일봉을 받아 개발용 측정을 돌리고 결과 표를 출력한다. 알림은 보내지 않는다.

측정 로직은 domain/checking/measure.py에 있고, 여기서는 시세를 받아 넘긴 뒤 결과 줄을 모으기만 한다.
"""

from collections.abc import Callable
from datetime import datetime

from signals.domain.checking.catalog import ready_systems
from signals.domain.checking.market import SEOUL, completed_candles, market_of
from signals.domain.checking.measure import DEFAULT_HORIZONS, measure, table_lines
from signals.domain.checking.system import System
from signals.services.check_service import by_symbol
from signals.services.ports import AlertRequestSource, MarketDataError, MarketDataSource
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
    alert_requests: AlertRequestSource,
    source: MarketDataSource,
    horizons: tuple[int, ...] = DEFAULT_HORIZONS,
) -> list[str]:
    symbols = tuple(by_symbol(await alert_requests.list_requests()))
    if not symbols:
        message = "알림 요청이 없습니다."
        log(message)
        return [message]
    return await run_measure(symbols, datetime.now(SEOUL), log, source, horizons)
