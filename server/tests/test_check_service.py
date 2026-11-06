"""서비스는 MarketDataSource와 Notifier 모양만 안다. 가짜를 넣어 토스·슬랙 없이 검사한다."""

import asyncio
from datetime import datetime, timezone
from pathlib import Path

from signals.domain.checking.market import Candle
from signals.repositories.base import MarketDataError, NotifyError
from signals.services.check_service import run_once

NOW = datetime(2026, 10, 26, 12, tzinfo=timezone.utc)


def _candle(day: int) -> Candle:
    close = 50.0 + (day % 2)  # 오르내려야 RSI가 50 근처라 아무 조건도 켜지지 않는다
    return Candle(
        timestamp=datetime(2026, 10, day, tzinfo=timezone.utc),
        open=close,
        high=close,
        low=close,
        close=close,
        volume=1,
        currency="USD",
    )


def _flat(close: float, day: int) -> Candle:
    return Candle(
        timestamp=datetime(2026, 9, day, tzinfo=timezone.utc),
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
    return asyncio.run(run_once(symbols, NOW, lambda _: None, source, notifier))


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
    assert "SOXL 알림 전송: RSI 매수" in lines


def test_condition_that_was_already_on_yesterday_is_logged_not_sent():
    notifier = FakeNotifier()
    lines = _run(FakeMarketData(falling=True), notifier, symbols=("SOXL",))
    assert notifier.sent == []
    assert "SOXL 계속 켜짐: RSI 매수" in lines
    assert "SOXL 새로 켜진 조건 없음" in lines


def test_console_notifier_writes_instead_of_sending():
    from signals.repositories.console import ConsoleNotifier

    written: list[str] = []
    lines = _run(FakeMarketData(first_drop=True), ConsoleNotifier(written.append), symbols=("SOXL",))
    assert len(written) == 1
    assert written[0].startswith("알림 본문 (보내지 않음)\n[SOXL] RSI 매수")
    assert "SOXL 알림 전송: RSI 매수" in lines


def test_notifier_failure_is_reported_and_does_not_stop():
    lines = _run(FakeMarketData(first_drop=True), FakeNotifier(failing=True), symbols=("SOXL", "005930"))
    assert any(line == "SOXL 알림 실패: 웹훅 거절" for line in lines)
    assert any("005930" in line for line in lines)


def test_services_import_shapes_not_implementations():
    """services의 import 줄에 구체 구현 이름이 없어야 한다. 설명 글은 보지 않는다."""
    folder = Path(__file__).resolve().parents[1] / "src" / "signals" / "services"
    for file in folder.glob("*.py"):
        imports = [
            line
            for line in file.read_text(encoding="utf-8").splitlines()
            if line.startswith(("from ", "import "))
        ]
        for name in ("toss", "slack", "kis", "google_identity", "account_repo", "sqlalchemy.exc"):
            assert not any(name in line for line in imports), f"{file.name}이 {name}를 import"
