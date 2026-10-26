from datetime import datetime, timezone

from hujimoto.domain.checking.market import Candle
from hujimoto.domain.checking.signals import alerts_for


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


def test_no_alert_when_there_is_no_candle():
    lines, alerts = alerts_for("SOXL", [])
    assert alerts == []
    assert "없습니다" in lines[0]


def test_message_order_and_wording(monkeypatch):
    candles = [_candle(50)] * 80

    monkeypatch.setattr("hujimoto.domain.checking.chart.fujimoto.rsi", lambda closes, period=14: 28.0)
    monkeypatch.setattr(
        "hujimoto.domain.checking.chart.fujimoto.macd",
        lambda closes: type("Macd", (), {"dif": 2.0, "signal": 1.0, "dif_previous": 1.5, "buy": True, "sell": False})(),
    )
    monkeypatch.setattr(
        "hujimoto.domain.checking.chart.fujimoto.ichimoku",
        lambda highs, lows, closes: type(
            "Cloud",
            (),
            {
                "tenkan": 12.0,
                "kijun": 10.0,
                "close": 50.0,
                "cloud_top": 40.0,
                "high_26_ago": 30.0,
                "buy": True,
            },
        )(),
    )

    lines, alerts = alerts_for("SOXL", candles)
    assert [alert.text.split("\n", 1)[0] for alert in alerts] == [
        "[SOXL] RSI 매수",
        "[SOXL] MACD 매수",
        "[SOXL] 일목 매수",
    ]
    assert any(line.startswith("RSI 28.00") for line in lines)


def test_rsi_sell_and_no_ichimoku_sell(monkeypatch):
    candles = [_candle(50)] * 80
    monkeypatch.setattr("hujimoto.domain.checking.chart.fujimoto.rsi", lambda closes, period=14: 71.0)
    monkeypatch.setattr("hujimoto.domain.checking.chart.fujimoto.macd", lambda closes: None)
    monkeypatch.setattr("hujimoto.domain.checking.chart.fujimoto.ichimoku", lambda highs, lows, closes: None)
    _, alerts = alerts_for("SOXL", candles)
    assert len(alerts) == 1
    assert alerts[0].text.startswith("[SOXL] RSI 매도")
