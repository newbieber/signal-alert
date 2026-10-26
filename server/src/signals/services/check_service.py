"""종목을 읽어 시세를 보고, 켜진 조건을 알림으로 보낸다."""

import asyncio
from datetime import datetime

from sqlalchemy.ext.asyncio import async_sessionmaker

from hujimoto.core.config import Settings
from hujimoto.domain.checking.market import SEOUL, completed_candles, forming_candle, market_of
from hujimoto.domain.checking.signals import alerts_for
from hujimoto.domain.checking.system import Alert
from hujimoto.repositories.slack import SlackError, post_message
from hujimoto.repositories.symbol_repo import SqlAlchemySymbolRepository
from hujimoto.repositories.toss import TossError, fetch_daily, fetch_token
from hujimoto.services.schedule import log


def _price(value: float, currency: str) -> str:
    if currency == "KRW":
        return f"{value:,.0f}원"
    return f"{value:,.2f} {currency}"


def run_once(settings: Settings, symbols: tuple[str, ...], now: datetime, write) -> list[str]:
    recorded: list[str] = []

    def emit(message: str) -> None:
        recorded.append(message)
        write(message)

    try:
        token = fetch_token(settings.tossinvest_client_id, settings.tossinvest_client_secret)
    except TossError as error:
        emit(f"토스 토큰 실패: {error}")
        return recorded
    for symbol in symbols:
        market = market_of(symbol)
        try:
            candles = fetch_daily(token, symbol)
        except TossError as error:
            emit(f"{symbol} 시세 실패: {error}")
            continue
        finished = completed_candles(candles, market, now)
        lines, alerts = alerts_for(symbol, finished)
        forming = forming_candle(candles, market, now)
        if forming is not None:
            session = forming.session_date(market)
            quote = f"오늘 봉 {session.isoformat()} 가격 {_price(forming.close, forming.currency)} (마감 전)"
            lines.append(quote)
            alerts = [Alert(f"{item.text}\n{quote}") for item in alerts]
        for line in lines:
            emit(line)
        if not alerts:
            emit(f"{symbol} 켜진 조건 없음")
            continue
        for alert in alerts:
            try:
                post_message(settings.slack_webhook_url, alert.text)
            except SlackError as error:
                emit(f"{symbol} 슬랙 실패: {error}")
                continue
            emit(f"{symbol} 슬랙 전송")
    return recorded


async def execute_check(settings: Settings, session_factory: async_sessionmaker) -> list[str]:
    async with session_factory() as session:
        symbols = await SqlAlchemySymbolRepository(session).list_codes()
    if not symbols:
        message = "종목이 없습니다."
        log(message)
        return [message]
    return await asyncio.to_thread(run_once, settings, symbols, datetime.now(SEOUL), log)
