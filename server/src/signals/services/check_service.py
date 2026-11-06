"""종목을 읽어 시세를 보고, 처음 켜진 조건만 알림으로 보낸다.

시세 출처는 MarketDataSource, 알림은 Notifier 모양으로만 안다.
토스인지 KIS인지, 슬랙인지 푸시인지는 create_app과 cli가 정한다.
매매법은 catalog.ready_systems()가 주는 것(판정 규칙이 있는 것)을 모두 돈다. 지금은 후지모토 하나다.
모든 종목을 기본 수치로 본다. 사람별 수치는 plan.md 12번 4단계에서 붙인다.

알림은 "어제는 꺼져 있다가 오늘 켜진" 조건에만 보낸다. 어제도 켜져 있던 조건은 로그에 "계속 켜짐"으로만 남긴다.
"""

from collections.abc import Callable
from datetime import datetime

from sqlalchemy.ext.asyncio import async_sessionmaker

from signals.domain.checking.catalog import ready_systems
from signals.domain.checking.market import SEOUL, completed_candles, forming_candle, market_of
from signals.domain.checking.report import alert_text, log_lines, price
from signals.domain.checking.system import System
from signals.repositories.base import MarketDataError, MarketDataSource, Notifier, NotifyError
from signals.repositories.symbol_repo import SqlAlchemySymbolRepository
from signals.services.schedule import log


async def run_once(
    symbols: tuple[str, ...],
    now: datetime,
    write: Callable[[str], None],
    source: MarketDataSource,
    notifier: Notifier,
    systems: tuple[System, ...] | None = None,
) -> list[str]:
    recorded: list[str] = []

    def emit(message: str) -> None:
        recorded.append(message)
        write(message)

    chosen = ready_systems() if systems is None else systems
    for symbol in symbols:
        market = market_of(symbol)
        try:
            candles = await source.fetch_daily(symbol)
        except MarketDataError as error:
            emit(f"{symbol} 시세 실패: {error}")
            continue
        finished = completed_candles(candles, market, now)
        forming = forming_candle(candles, market, now)
        quote: str | None = None
        if forming is not None:
            session = forming.session_date(market)
            quote = f"오늘 봉 {session.isoformat()} 가격 {price(forming.close, forming.currency)} (마감 전)"
        for system in chosen:
            await _check_one(system, symbol, finished, quote, emit, notifier)
    return recorded


async def _check_one(
    system: System,
    symbol: str,
    finished: list,
    quote: str | None,
    emit: Callable[[str], None],
    notifier: Notifier,
) -> None:
    result = system.check(symbol, finished, None)
    for line in log_lines(system, result):
        emit(line)
    if quote is not None:
        emit(quote)
    ongoing = [system.condition(item.key).name for item in result.fired if not item.newly]
    if ongoing:
        emit(f"{symbol} 계속 켜짐: {', '.join(ongoing)}")
    fresh = result.newly_fired
    if not fresh:
        emit(f"{symbol} 새로 켜진 조건 없음")
        return
    params = system.defaults()
    for item in fresh:
        text = alert_text(system, result, item, params)
        if quote is not None:
            text = f"{text}\n{quote}"
        try:
            await notifier.send(text)
        except NotifyError as error:
            emit(f"{symbol} 알림 실패: {error}")
            continue
        emit(f"{symbol} 알림 전송: {system.condition(item.key).name}")


async def execute_check(
    session_factory: async_sessionmaker,
    source: MarketDataSource,
    notifier: Notifier,
) -> list[str]:
    async with session_factory() as session:
        symbols = await SqlAlchemySymbolRepository(session).list_codes()
    if not symbols:
        message = "종목이 없습니다."
        log(message)
        return [message]
    return await run_once(symbols, datetime.now(SEOUL), log, source, notifier)
