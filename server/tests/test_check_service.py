"""서비스는 MarketDataSource 모양만 안다. 가짜 출처를 넣어 토스 없이 검사한다."""

from datetime import datetime, time, timezone
from pathlib import Path

from signals.core.config import Settings
from signals.domain.checking.market import Candle
from signals.repositories.base import MarketDataError
from signals.services.check_service import run_once


def _settings() -> Settings:
    return Settings(
        slack_webhook_url="https://example.invalid",
        tossinvest_client_id="id",
        tossinvest_client_secret="secret",
        run_at=time(7, 10),
        symbols_file=Path("symbols.txt"),
        database_url="sqlite+aiosqlite:///:memory:",
    )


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


class FakeMarketData:
    def __init__(self, failing: set[str] = frozenset()) -> None:
        self.asked: list[str] = []
        self._failing = failing

    def fetch_daily(self, symbol: str, count: int = 200) -> list[Candle]:
        self.asked.append(symbol)
        if symbol in self._failing:
            raise MarketDataError("연결 실패")
        return [_candle(day) for day in range(1, 21)]


def test_asks_the_source_once_per_symbol(monkeypatch):
    monkeypatch.setattr("signals.services.check_service.post_message", lambda url, text: None)
    source = FakeMarketData()
    lines = run_once(_settings(), ("SOXL", "005930"), datetime(2026, 10, 26, 12, tzinfo=timezone.utc), lambda _: None, source)
    assert source.asked == ["SOXL", "005930"]
    assert any("SOXL 켜진 조건 없음" in line for line in lines)


def test_one_failing_symbol_does_not_stop_the_rest(monkeypatch):
    monkeypatch.setattr("signals.services.check_service.post_message", lambda url, text: None)
    source = FakeMarketData(failing={"SOXL"})
    lines = run_once(_settings(), ("SOXL", "005930"), datetime(2026, 10, 26, 12, tzinfo=timezone.utc), lambda _: None, source)
    assert lines[0] == "SOXL 시세 실패: 연결 실패"
    assert source.asked == ["SOXL", "005930"]


def test_service_does_not_import_toss():
    import signals.services.check_service as module

    assert "toss" not in Path(module.__file__).read_text(encoding="utf-8").lower()
