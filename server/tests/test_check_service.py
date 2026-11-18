"""서비스는 MarketDataSource·Notifier 포트만 알기 때문에 가짜 구현체를 넣어 토스·슬랙 없이 검사할 수 있다."""

import ast
import asyncio
import sys
from datetime import UTC, datetime
from pathlib import Path

from signals.domain.checking.alert_request import AlertRequest
from signals.domain.checking.catalog import ready_systems
from signals.domain.checking.market import Candle
from signals.services.check_service import execute_check, run_once
from signals.services.ports import MarketDataError, NotifyError

NOW = datetime(2026, 10, 26, 12, tzinfo=UTC)
METHOD = ready_systems()[0].key  # 지금은 후지모토 하나


def _candle(day: int) -> Candle:
    close = 50.0 + (day % 2)  # 오르내려야 RSI가 50 근처에 머물러 아무 조건도 켜지지 않는다
    return Candle(
        timestamp=datetime(2026, 10, day, tzinfo=UTC),
        open=close,
        high=close,
        low=close,
        close=close,
        volume=1,
        currency="USD",
    )


def _flat(close: float, day: int) -> Candle:
    return Candle(
        timestamp=datetime(2026, 9, day, tzinfo=UTC),
        open=close,
        high=close,
        low=close,
        close=close,
        volume=1,
        currency="USD",
    )


def _falling(day: int) -> Candle:
    return _flat(100.0 - day, day)  # 매일 내려가면 어제도 오늘도 RSI 0 → RSI 매수가 계속 켜져 있다


def _first_drop() -> list[Candle]:
    return [_flat(50.0, day) for day in range(1, 16)] + [_flat(40.0, 16)]  # 어제까지 RSI 100, 오늘 0 → 처음 켜짐


class FakeMarketData:
    def __init__(self, failing: set[str] = frozenset(), falling: bool = False, first_drop: bool = False) -> None:
        self.asked: list[str] = []
        self._failing = failing
        self._falling = falling
        self._first_drop = first_drop

    async def fetch_daily(self, symbol: str, count: int = 200) -> list[Candle]:
        self.asked.append(symbol)
        if symbol in self._failing:
            raise MarketDataError("연결 실패")
        if self._first_drop:
            return _first_drop()
        if self._falling:
            return [_falling(day) for day in range(1, 21)]
        return [_candle(day) for day in range(1, 21)]


class FakeNotifier:
    def __init__(self, failing: bool = False) -> None:
        self.sent: list[str] = []
        self._failing = failing

    async def send(self, text: str) -> None:
        if self._failing:
            raise NotifyError("웹훅 거절")
        self.sent.append(text)


def _run(source, notifier, symbols=("SOXL", "005930")) -> list[str]:
    requests = tuple(AlertRequest(symbol=symbol, method=METHOD) for symbol in symbols)
    return _run_requests(source, notifier, requests)


def _run_requests(source, notifier, requests: tuple[AlertRequest, ...]) -> list[str]:
    """검사는 보낼 알림(PendingAlert)만 만든다. 여기서는 릴레이 대신 바로 notifier에 넘겨 본문을 확인한다."""

    async def go() -> list[str]:
        report = await run_once(requests, NOW, lambda _: None, source)
        for alert in report.alerts:
            await notifier.send(alert.text)
        return report.lines

    return asyncio.run(go())


def _rsi_buy_key() -> str:
    system = ready_systems()[0]
    return next(item.key for item in system.conditions if item.name == "RSI 매수")


def test_only_requested_conditions_are_sent():
    other = frozenset({"no-such-condition"})
    notifier = FakeNotifier()
    lines = _run_requests(FakeMarketData(first_drop=True), notifier, (AlertRequest("SOXL", METHOD, other),))
    assert notifier.sent == []
    assert "SOXL 새로 켜진 조건 없음" in lines


def test_requested_condition_is_sent():
    notifier = FakeNotifier()
    request = AlertRequest("SOXL", METHOD, frozenset({_rsi_buy_key()}))
    _run_requests(FakeMarketData(first_drop=True), notifier, (request,))
    assert len(notifier.sent) == 1
    assert notifier.sent[0].startswith("[SOXL] RSI 매수")


def test_two_requests_on_one_symbol_fetch_candles_once():
    source = FakeMarketData()
    requests = (AlertRequest("SOXL", METHOD), AlertRequest("SOXL", METHOD, frozenset({_rsi_buy_key()})))
    _run_requests(source, FakeNotifier(), requests)
    assert source.asked == ["SOXL"]


def test_request_for_a_method_without_rules_is_reported():
    lines = _run_requests(FakeMarketData(), FakeNotifier(), (AlertRequest("SOXL", "no-such-method"),))
    assert lines == ["SOXL 판정 규칙이 없는 매매법: no-such-method"]


def test_no_requests_means_nothing_is_checked():
    class Empty:
        async def list_requests(self):
            return ()

    source = FakeMarketData()
    lines = asyncio.run(execute_check(Empty(), source, FakeNotifier()))
    assert lines == ["알림 요청이 없습니다."]
    assert source.asked == []


def test_asks_the_source_once_per_symbol():
    source = FakeMarketData()
    lines = _run(source, FakeNotifier())
    assert source.asked == ["SOXL", "005930"]
    assert any("SOXL 새로 켜진 조건 없음" in line for line in lines)


def test_one_failing_symbol_does_not_stop_the_rest():
    source = FakeMarketData(failing={"SOXL"})
    lines = _run(source, FakeNotifier())
    assert lines[0] == "SOXL 시세 실패: 연결 실패"
    assert source.asked == ["SOXL", "005930"]


def test_newly_fired_condition_goes_to_the_notifier():
    notifier = FakeNotifier()
    lines = _run(FakeMarketData(first_drop=True), notifier, symbols=("SOXL",))
    assert len(notifier.sent) == 1
    assert notifier.sent[0].startswith("[SOXL] RSI 매수")
    assert "SOXL 새로 켜짐: RSI 매수" in lines


def test_condition_that_was_already_on_yesterday_is_logged_not_sent():
    notifier = FakeNotifier()
    lines = _run(FakeMarketData(falling=True), notifier, symbols=("SOXL",))
    assert notifier.sent == []
    assert "SOXL 계속 켜짐: RSI 매수" in lines
    assert "SOXL 새로 켜진 조건 없음" in lines


def test_console_notifier_writes_instead_of_sending():
    from signals.adapters.notify.console import ConsoleNotifier

    written: list[str] = []
    lines = _run(FakeMarketData(first_drop=True), ConsoleNotifier(written.append), symbols=("SOXL",))
    assert len(written) == 1
    assert written[0].startswith("알림 본문 (보내지 않음)\n[SOXL] RSI 매수")
    assert "SOXL 새로 켜짐: RSI 매수" in lines


def test_newly_fired_alert_uses_the_session_date_as_dedupe_key():
    report = asyncio.run(
        run_once((AlertRequest("SOXL", METHOD),), NOW, lambda _: None, FakeMarketData(first_drop=True))
    )
    [alert] = report.alerts
    assert (alert.symbol, alert.method, alert.condition) == ("SOXL", METHOD, _rsi_buy_key())
    assert alert.dedupe_key == "2026-09-15"  # 마지막 봉 09-16 00:00 UTC = 뉴욕 09-15, 그 시장의 거래일


def test_checking_does_not_send_anything_itself():
    """매일 검사는 알림을 보내지 않는다. 보낼 알림은 alerts(outbox)에 넣고 릴레이가 보낸다."""
    report = asyncio.run(
        run_once((AlertRequest("SOXL", METHOD),), NOW, lambda _: None, FakeMarketData(first_drop=True))
    )
    assert len(report.alerts) == 1


def test_preview_notifier_failure_is_reported_and_does_not_stop():
    class Requests:
        async def list_requests(self):
            return (AlertRequest("SOXL", METHOD), AlertRequest("005930", METHOD))

    lines = asyncio.run(execute_check(Requests(), FakeMarketData(first_drop=True), FakeNotifier(failing=True)))
    assert "SOXL 알림 실패: 웹훅 거절" in lines
    assert any("005930" in line for line in lines)


def test_services_import_only_allowed_modules():
    """허용 목록: services는 표준 라이브러리와 signals.core·domain·services(ports 포함)만 import한다 (ADR-0020).

    금지 목록은 새 어댑터가 생길 때마다 이름을 더해야 해서 symbol_repo를 놓친 적이 있다.
    허용 목록은 어댑터가 늘어도 고칠 필요가 없고, SQLAlchemy·httpx·FastAPI 같은 외부 라이브러리도 함께 막는다.
    """
    allowed = ("signals.core", "signals.domain", "signals.services")
    folder = Path(__file__).resolve().parents[1] / "src" / "signals" / "services"
    found: list[str] = []
    for file in sorted(folder.glob("*.py")):
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names = [node.module]
            else:
                continue
            for name in names:
                if name.split(".")[0] in sys.stdlib_module_names:
                    continue
                if name == "signals" or not name.startswith(allowed):
                    found.append(f"{file.name}: {name}")
    assert found == [], f"services가 허용 목록 밖을 import한다: {found}"
