"""알림 요청을 읽어 그 종목의 시세를 확인하고, 요청한 조건 중 처음 켜진 것만 알림으로 보낸다.

종목 목록(stocks) 전체를 검사하지 않는다. 알림 요청(AlertRequest)이 있는 종목만 본다 (ADR-0022).
지금 요청은 alert_requests 테이블에서 오고(종목·매매법, 조건은 모두), 회원별 요청은 plan.md 12번 4~6단계에서 붙인다.
시세는 종목마다 한 번만 받고, 그 종목의 요청마다 매매법을 돌린다.

시세 출처는 MarketDataSource, 알림은 Notifier 인터페이스로만 다룬다.
토스인지 KIS인지, 슬랙인지 푸시인지는 조립 지점인 create_app과 cli가 정한다.
매매법은 catalog.ready_systems()가 돌려주는 것(판정 규칙이 있는 것) 중 요청한 것만 돌리며, 지금은 후지모토 하나뿐이다.
기본 수치로 검사한다. 사람별 수치는 plan.md 12번 4단계에서 붙인다.

알림은 "어제는 꺼져 있다가 오늘 켜진" 조건에만 보낸다. 어제도 켜져 있던 조건은 로그에 "계속 켜짐"으로만 남긴다.
"""

from collections.abc import Callable
from datetime import datetime

from signals.domain.checking.alert_request import AlertRequest
from signals.domain.checking.catalog import ready_systems
from signals.domain.checking.market import SEOUL, completed_candles, forming_candle, market_of
from signals.domain.checking.report import alert_text, log_lines, price
from signals.domain.checking.system import System
from signals.services.ports import AlertRequestSource, MarketDataError, MarketDataSource, Notifier, NotifyError
from signals.services.schedule import log


def by_symbol(requests: tuple[AlertRequest, ...]) -> dict[str, list[AlertRequest]]:
    """요청을 종목별로 묶는다. 처음 나온 순서를 지킨다."""
    grouped: dict[str, list[AlertRequest]] = {}
    for request in requests:
        grouped.setdefault(request.symbol, []).append(request)
    return grouped


async def run_once(
    requests: tuple[AlertRequest, ...],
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

    chosen = {system.key: system for system in (ready_systems() if systems is None else systems)}
    for symbol, wanted in by_symbol(requests).items():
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
        for request in wanted:
            system = chosen.get(request.method)
            if system is None:
                emit(f"{symbol} 판정 규칙이 없는 매매법: {request.method}")
                continue
            await _check_one(system, request, finished, quote, emit, notifier)
    return recorded


async def _check_one(
    system: System,
    request: AlertRequest,
    finished: list,
    quote: str | None,
    emit: Callable[[str], None],
    notifier: Notifier,
) -> None:
    symbol = request.symbol
    result = system.check(symbol, finished, None)
    for line in log_lines(system, result):
        emit(line)
    if quote is not None:
        emit(quote)
    ongoing = [system.condition(item.key).name for item in result.fired if not item.newly]
    if ongoing:
        emit(f"{symbol} 계속 켜짐: {', '.join(ongoing)}")
    fresh = [item for item in result.newly_fired if request.wants(item.key)]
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
    alert_requests: AlertRequestSource,
    source: MarketDataSource,
    notifier: Notifier,
) -> list[str]:
    requests = await alert_requests.list_requests()
    if not requests:
        message = "알림 요청이 없습니다."
        log(message)
        return [message]
    return await run_once(requests, datetime.now(SEOUL), log, source, notifier)
