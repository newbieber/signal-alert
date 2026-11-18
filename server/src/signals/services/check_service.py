"""알림 요청을 읽어 그 종목의 시세를 확인하고, 요청한 조건 중 처음 켜진 것만 알림으로 보낸다.

종목 목록(stocks) 전체를 검사하지 않는다. 알림 요청(AlertRequest)이 있는 종목만 본다 (ADR-0022).
지금 요청은 alert_requests 테이블에서 오고(종목·매매법, 조건은 모두), 회원별 요청은 plan.md 12번 4~6단계에서 붙인다.
시세는 종목마다 한 번만 받고, 그 종목의 요청마다 매매법을 돌린다.

시세 출처는 MarketDataSource, 알림은 Notifier 인터페이스로만 다룬다.
토스인지 KIS인지, 슬랙인지 푸시인지는 조립 지점인 create_app과 cli가 정한다.
매매법은 catalog.ready_systems()가 돌려주는 것(판정 규칙이 있는 것) 중 요청한 것만 돌리며, 지금은 후지모토 하나뿐이다.
기본 수치로 검사한다. 사람별 수치는 plan.md 12번 4단계에서 붙인다.

알림은 "어제는 꺼져 있다가 오늘 켜진" 조건에만 보낸다. 어제도 켜져 있던 조건은 로그에 "계속 켜짐"으로만 남긴다.

매일 검사(execute_daily_check, `signal --once`)는 시장마다 check_runs에 실행을 먼저 잡고, 잡은 시장만 검사한다 (ADR-0019).
다른 실행이 이미 잡았으면 "이미 시작됨"으로 건너뛴다. 이건 장애가 아니라 예상한 결과다.
미리 보기(execute_check, `signal --once --no-notify`)는 알림을 보내지 않으므로 실행 기록을 남기지 않는다.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime

from signals.domain.checking.alert_request import AlertRequest
from signals.domain.checking.catalog import ready_systems
from signals.domain.checking.check_run import FAILED, STALE_AFTER, SUCCEEDED
from signals.domain.checking.market import (
    SEOUL,
    completed_candles,
    forming_candle,
    last_completed_session_date,
    market_of,
)
from signals.domain.checking.report import alert_text, log_lines, price
from signals.domain.checking.system import System
from signals.services.ports import (
    AlertRequestSource,
    CheckRunRepository,
    MarketDataError,
    MarketDataSource,
    Notifier,
    NotifyError,
)
from signals.services.schedule import log


@dataclass
class CheckReport:
    """한 번 검사한 결과. lines는 터미널에 찍은 줄, unfetched는 시세를 받지 못한 종목이다."""

    lines: list[str] = field(default_factory=list)
    unfetched: list[str] = field(default_factory=list)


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
) -> CheckReport:
    report = CheckReport()

    def emit(message: str) -> None:
        report.lines.append(message)
        write(message)

    chosen = {system.key: system for system in (ready_systems() if systems is None else systems)}
    for symbol, wanted in by_symbol(requests).items():
        market = market_of(symbol)
        try:
            candles = await source.fetch_daily(symbol)
        except MarketDataError as error:
            emit(f"{symbol} 시세 실패: {error}")
            report.unfetched.append(symbol)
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
    return report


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
    """실행 기록 없이 한 번 검사한다. 미리 보기(--no-notify)용이다."""
    requests = await alert_requests.list_requests()
    if not requests:
        message = "알림 요청이 없습니다."
        log(message)
        return [message]
    report = await run_once(requests, datetime.now(SEOUL), log, source, notifier)
    return report.lines


@dataclass
class DailyCheckReport:
    lines: list[str] = field(default_factory=list)
    failed_markets: list[str] = field(default_factory=list)


def by_market(requests: tuple[AlertRequest, ...]) -> dict[str, tuple[AlertRequest, ...]]:
    grouped: dict[str, list[AlertRequest]] = {}
    for request in requests:
        grouped.setdefault(market_of(request.symbol), []).append(request)
    return {market: tuple(items) for market, items in grouped.items()}


async def execute_daily_check(
    alert_requests: AlertRequestSource,
    check_runs: CheckRunRepository,
    source: MarketDataSource,
    notifier: Notifier,
    clock: Callable[[], datetime] = lambda: datetime.now(SEOUL),
) -> DailyCheckReport:
    """매일 검사. 시장마다 그 시장의 마지막으로 끝난 거래일 실행을 잡고, 잡은 시장만 검사한다.

    실패(failed)로 남기는 경우: 예외가 났을 때(다시 올린다), 그 시장의 종목 시세를 하나도 받지 못했을 때(토스 장애).
    일부 종목만 시세를 못 받은 경우는 성공으로 남기고 로그에 실패를 적는다. 다시 돌리면 다른 종목 알림이 두 번 가기
    때문이다. 알림 중복 막기 키(alerts outbox, ADR-0015 3번)가 생기면 이 규칙을 다시 본다.
    """
    started = clock()
    daily = DailyCheckReport()

    def emit(message: str) -> None:
        daily.lines.append(message)
        log(message)

    requests = await alert_requests.list_requests()
    if not requests:
        emit("알림 요청이 없습니다.")
        return daily
    for market, wanted in by_market(requests).items():
        session = last_completed_session_date(market, started)
        run = await check_runs.claim(market, session, started, started - STALE_AFTER)
        if run is None:
            emit(f"{market} {session.isoformat()} 검사는 이미 시작됐거나 끝났습니다. 건너뜁니다.")
            continue
        emit(f"{market} {session.isoformat()} 검사 시작")
        try:
            report = await run_once(wanted, started, log, source, notifier)
        except Exception:
            await check_runs.finish(run, FAILED, clock())
            log(f"{market} {session.isoformat()} 검사 실패로 기록. 다시 돌리면 이어서 검사합니다.")
            raise
        daily.lines.extend(report.lines)
        checked_none = len(report.unfetched) == len(by_symbol(wanted))
        status = FAILED if checked_none else SUCCEEDED
        if not await check_runs.finish(run, status, clock()):
            emit(
                f"{market} {session.isoformat()} 검사가 너무 오래 걸려 다른 실행이 넘겨받았습니다. 기록을 고치지 않습니다."
            )
            continue
        if status == FAILED:
            daily.failed_markets.append(market)
            emit(f"{market} {session.isoformat()} 시세를 하나도 받지 못해 실패로 기록. 다시 돌리면 이어서 검사합니다.")
        else:
            emit(f"{market} {session.isoformat()} 검사 끝")
    return daily
