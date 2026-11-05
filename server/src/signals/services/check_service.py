"""종목을 읽어 시세를 보고, 켜진 조건을 알림으로 보낸다.

시세 출처는 MarketDataSource, 알림은 Notifier 모양으로만 안다.
토스인지 KIS인지, 슬랙인지 푸시인지는 create_app과 cli가 정한다.
지금은 모든 종목을 후지모토 기본 수치로 본다. 사람별 수치는 plan.md 12번 4단계에서 붙인다.
"""

from collections.abc import Callable
from datetime import datetime

from sqlalchemy.ext.asyncio import async_sessionmaker

from signals.domain.checking.chart.fujimoto import SYSTEM as FUJIMOTO
from signals.domain.checking.market import SEOUL, completed_candles, forming_candle, market_of
from signals.domain.checking.report import alert_text, log_lines, price
from signals.repositories.base import MarketDataError, MarketDataSource, Notifier, NotifyError
from signals.repositories.symbol_repo import SqlAlchemySymbolRepository
from signals.services.schedule import log


async def run_once(
    symbols: tuple[str, ...],
    now: datetime,
    write: Callable[[str], None],
    source: MarketDataSource,
    notifier: Notifier,
) -> list[str]:
    recorded: list[str] = []

    def emit(message: str) -> None:
        recorded.append(message)
        write(message)

    assert FUJIMOTO.evaluate is not None
    params = FUJIMOTO.defaults()
    for symbol in symbols:
        market = market_of(symbol)
        try:
            candles = await source.fetch_daily(symbol)
        except MarketDataError as error:
            emit(f"{symbol} 시세 실패: {error}")
            continue
        finished = completed_candles(candles, market, now)
        result = FUJIMOTO.evaluate(symbol, finished, None)
        lines = log_lines(result)
        texts = [alert_text(result, item, params) for item in result.fired]
        forming = forming_candle(candles, market, now)
        if forming is not None:
            session = forming.session_date(market)
            quote = f"오늘 봉 {session.isoformat()} 가격 {price(forming.close, forming.currency)} (마감 전)"
            lines.append(quote)
            texts = [f"{text}\n{quote}" for text in texts]
        for line in lines:
            emit(line)
        if not texts:
            emit(f"{symbol} 켜진 조건 없음")
            continue
        for text in texts:
            try:
                await notifier.send(text)
            except NotifyError as error:
                emit(f"{symbol} 알림 실패: {error}")
                continue
            emit(f"{symbol} 알림 전송")
    return recorded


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
