"""알림 요청을 읽어 그 종목의 시세를 확인하고, 요청한 조건 중 처음 켜진 것만 보낼 알림(PendingAlert)으로 만든다.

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
매일 검사는 알림을 직접 보내지 않는다. 보낼 알림을 alerts(outbox)에 넣고, 보내기는 릴레이(relay_service)가 한다.
미리 보기(execute_check, `signal --once --no-notify`)는 DB에 아무것도 쓰지 않고 알림 본문을 Notifier(터미널)로 바로 낸다.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime

from signals.domain.checking.alert import PendingAlert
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
    DailyCandleReader,
    MarketDataError,
    Notifier,
    NotifyError,
)
from signals.services.schedule import log


@dataclass
class CheckReport:
    """한 번 검사한 결과. lines는 터미널에 찍은 줄, unfetched는 시세를 받지 못한 종목, alerts는 보낼 알림이다."""

    lines: list[str] = field(default_factory=list)
    unfetched: list[str] = field(default_factory=list)
    alerts: list[PendingAlert] = field(default_factory=list)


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
    source: DailyCandleReader,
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
            report.alerts.extend(_check_one(system, request, finished, quote, emit))
    return report


def _check_one(
    system: System,
    request: AlertRequest,
    finished: list,
    quote: str | None,
    emit: Callable[[str], None],
) -> list[PendingAlert]:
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
    if not fresh or result.session is None:
        emit(f"{symbol} 새로 켜진 조건 없음")
        return []
    params = system.defaults()
    alerts: list[PendingAlert] = []
    for item in fresh:
        text = alert_text(system, result, item, params)
        if quote is not None:
            text = f"{text}\n{quote}"
        # 일봉 매매법의 중복 막기 키는 판정한 거래일이다. 같은 날을 다시 검사해도 같은 키라 DB가 두 번 넣지 않는다.
        alerts.append(PendingAlert(symbol, system.key, item.key, result.session.isoformat(), text))
        emit(f"{symbol} 새로 켜짐: {system.condition(item.key).name}")
    return alerts


async def execute_check(
    alert_requests: AlertRequestSource,
    source: DailyCandleReader,
    notifier: Notifier,
) -> list[str]:
    """DB에 쓰지 않고 한 번 검사해 알림 본문을 notifier로 바로 낸다. 미리 보기(--no-notify)용이다."""
    requests = await alert_requests.list_requests()
    if not requests:
        message = "알림 요청이 없습니다."
        log(message)
        return [message]
    report = await run_once(requests, datetime.now(SEOUL), log, source)
    for alert in report.alerts:
        try:
            await notifier.send(alert.text)
        except NotifyError as error:
            report.lines.append(f"{alert.symbol} 알림 실패: {error}")
            log(report.lines[-1])
    return report.lines


@dataclass
class DailyCheckReport:
    lines: list[str] = field(default_factory=list)
    failed_markets: list[str] = field(default_factory=list)
    saved_alerts: int = 0


def by_market(requests: tuple[AlertRequest, ...]) -> dict[str, tuple[AlertRequest, ...]]:
    grouped: dict[str, list[AlertRequest]] = {}
    for request in requests:
        grouped.setdefault(market_of(request.symbol), []).append(request)
    return {market: tuple(items) for market, items in grouped.items()}


async def execute_daily_check(
    alert_requests: AlertRequestSource,
    check_runs: CheckRunRepository,
    source: DailyCandleReader,
    clock: Callable[[], datetime] = lambda: datetime.now(SEOUL),
    refresh: Callable[[list[str], datetime], Awaitable[set[str]]] | None = None,
) -> DailyCheckReport:
    """매일 검사. 시장마다 그 시장의 마지막으로 끝난 거래일 실행을 잡고, 잡은 시장만 검사한다.

    refresh가 있으면 실행을 잡은 뒤 먼저 그 시장 종목의 일봉을 수집하고(daily_candles), source는 저장한 일봉을 읽는다.
    수집하지 못한 종목은 판정하지 않고 시세 실패로 센다. 어제까지의 봉으로 판정하면 오늘 켜진 조건을 못 보고
    succeeded로 끝나 다시 돌리지도 않는다. 실패로 남기면 다시 돌릴 때 수집부터 다시 한다.

    끝나면 보낼 알림(alerts)과 실행 상태를 한 트랜잭션에 저장한다(check_runs.complete).
    실패(failed)로 남기는 경우: 예외가 났을 때(알림 없이 기록하고 다시 올린다), 종목 하나라도 시세를 받지 못했을 때.
    다시 돌려도 이미 넣은 알림은 중복 막기 키가 막으므로, 못 받은 종목만 새로 알림이 생긴다.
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
            missed: list[str] = []
            if refresh is not None:
                symbols = list(by_symbol(wanted))
                fresh = await refresh(symbols, started)
                missed = [symbol for symbol in symbols if symbol not in fresh]
                for symbol in missed:
                    emit(f"{symbol} 일봉 수집 실패, 판정하지 않음")
                wanted = tuple(request for request in wanted if request.symbol in fresh)
            report = await run_once(wanted, started, log, source)
            report.unfetched = missed + report.unfetched
        except Exception:
            await check_runs.finish(run, FAILED, clock())
            log(f"{market} {session.isoformat()} 검사 실패로 기록. 다시 돌리면 이어서 검사합니다.")
            raise
        daily.lines.extend(report.lines)
        status = FAILED if report.unfetched else SUCCEEDED
        saved = await check_runs.complete(run, status, report.alerts, clock())
        if saved is None:
            emit(
                f"{market} {session.isoformat()} 검사가 너무 오래 걸려 다른 실행이 넘겨받았습니다. 알림과 기록을 저장하지 않습니다."
            )
            continue
        daily.saved_alerts += saved
        if status == FAILED:
            daily.failed_markets.append(market)
            emit(
                f"{market} {session.isoformat()} 시세 실패 {len(report.unfetched)}개({', '.join(report.unfetched)}), "
                f"알림 {saved}개 저장. 실패로 기록. 다시 돌리면 이어서 검사합니다."
            )
        else:
            emit(f"{market} {session.isoformat()} 검사 끝, 알림 {saved}개 저장")
    return daily
