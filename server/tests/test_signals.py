"""후지모토 판정은 구조를 돌려주고, 글은 report가 만든다."""

from datetime import datetime, timezone

from signals.domain.checking.chart import fujimoto
from signals.domain.checking.chart.fujimoto import SYSTEM, evaluate
from signals.domain.checking.market import Candle
from signals.domain.checking.report import alert_text, log_lines


def _candle(close: float, high: float | None = None) -> Candle:
    return Candle(
        timestamp=datetime(2026, 10, 21, tzinfo=timezone.utc),
        open=close,
        high=close if high is None else high,
        low=close,
        close=close,
        volume=1,
        currency="USD",
    )


def _fake_indicators(monkeypatch, rsi_value: float, macd_buy: bool = True, cloud: bool = True) -> None:
    monkeypatch.setattr(fujimoto, "rsi", lambda closes, period=14: rsi_value)
    monkeypatch.setattr(
        fujimoto,
        "macd",
        lambda closes, fast=12, slow=26, signal_period=9: None
        if not macd_buy
        else type("Macd", (), {"dif": 2.0, "signal": 1.0, "dif_previous": 1.5, "buy": True, "sell": False})(),
    )
    monkeypatch.setattr(
        fujimoto,
        "ichimoku",
        lambda highs, lows, closes, *periods: None
        if not cloud
        else type(
            "Cloud",
            (),
            {"tenkan": 12.0, "kijun": 10.0, "close": 50.0, "cloud_top": 40.0, "high_26_ago": 30.0, "buy": True},
        )(),
    )


def test_no_candle_gives_empty_evaluation():
    result = evaluate("SOXL", [])
    assert result.conditions == ()
    assert result.fired == ()
    assert "없습니다" in log_lines(result)[0]


def test_fired_conditions_keep_rsi_macd_ichimoku_order(monkeypatch):
    _fake_indicators(monkeypatch, rsi_value=28.0)
    result = evaluate("SOXL", [_candle(50)] * 80)
    assert [item.key for item in result.fired] == ["rsi_buy", "macd_buy", "ichimoku_buy"]
    texts = [alert_text(result, item, SYSTEM.defaults()) for item in result.fired]
    assert [text.split("\n", 1)[0] for text in texts] == [
        "[SOXL] RSI 매수",
        "[SOXL] MACD 매수",
        "[SOXL] 일목 매수",
    ]
    assert any(line.startswith("RSI 28.00") for line in log_lines(result))


def test_rsi_sell_and_no_ichimoku_sell(monkeypatch):
    _fake_indicators(monkeypatch, rsi_value=71.0, macd_buy=False, cloud=False)
    result = evaluate("SOXL", [_candle(50)] * 80)
    assert [item.key for item in result.fired] == ["rsi_sell"]
    assert alert_text(result, result.fired[0], SYSTEM.defaults()).startswith("[SOXL] RSI 매도")
    unavailable = [item for item in result.conditions if item.reason is not None]
    assert {item.key for item in unavailable} == {"macd_buy", "macd_sell", "ichimoku_buy"}


def test_user_threshold_changes_the_verdict(monkeypatch):
    _fake_indicators(monkeypatch, rsi_value=35.0, macd_buy=False, cloud=False)
    candles = [_candle(50)] * 80
    assert evaluate("SOXL", candles).fired == ()
    loosened = evaluate("SOXL", candles, {"rsi_buy": 40})
    assert [item.key for item in loosened.fired] == ["rsi_buy"]


def test_system_declares_parameters_and_conditions():
    assert SYSTEM.defaults()["rsi_period"] == 14
    assert SYSTEM.resolve({"rsi_buy": 25, "unknown": 1})["rsi_buy"] == 25
    assert "unknown" not in SYSTEM.resolve({"unknown": 1})
    assert [item.key for item in SYSTEM.conditions] == ["rsi_buy", "rsi_sell", "macd_buy", "macd_sell", "ichimoku_buy"]
