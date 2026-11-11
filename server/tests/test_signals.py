"""후지모토 판정은 구조화된 데이터를 돌려주고, 알림 문장은 report가 만든다."""

from datetime import UTC, datetime

from signals.domain.checking.chart import fujimoto
from signals.domain.checking.chart.fujimoto import SYSTEM, evaluate
from signals.domain.checking.market import Candle
from signals.domain.checking.report import alert_text, log_lines


def _candle(close: float, high: float | None = None) -> Candle:
    return Candle(
        timestamp=datetime(2026, 10, 21, tzinfo=UTC),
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
        lambda closes, fast=12, slow=26, signal_period=9: (
            None
            if not macd_buy
            else type("Macd", (), {"dif": 2.0, "signal": 1.0, "dif_previous": 1.5, "buy": True, "sell": False})()
        ),
    )
    monkeypatch.setattr(
        fujimoto,
        "ichimoku",
        lambda highs, lows, closes, *periods: (
            None
            if not cloud
            else type(
                "Cloud",
                (),
                {"tenkan": 12.0, "kijun": 10.0, "close": 50.0, "cloud_top": 40.0, "high_26_ago": 30.0, "buy": True},
            )()
        ),
    )


def test_no_candle_gives_empty_evaluation():
    result = evaluate("SOXL", [])
    assert result.conditions == ()
    assert result.fired == ()
    assert "없습니다" in log_lines(SYSTEM, result)[0]


def test_fired_conditions_keep_rsi_macd_ichimoku_order(monkeypatch):
    _fake_indicators(monkeypatch, rsi_value=28.0)
    result = evaluate("SOXL", [_candle(50)] * 80)
    assert [item.key for item in result.fired] == ["rsi_buy", "macd_buy", "ichimoku_buy", "fujimoto_buy"]
    texts = [alert_text(SYSTEM, result, item, SYSTEM.defaults()) for item in result.fired]
    assert [text.split("\n", 1)[0] for text in texts] == [
        "[SOXL] RSI 매수",
        "[SOXL] MACD 매수",
        "[SOXL] 일목 매수",
        "[SOXL] 종합 매수",
    ]
    assert texts[3].split("\n")[1] == "최근 20일 안에 RSI 매수 20일 → 그 뒤 MACD 매수 20일 → 오늘 일목 매수"
    lines = log_lines(SYSTEM, result)
    assert any(line.startswith("RSI 28.00") for line in lines)
    assert any(line.startswith("MACD 선 2.00") for line in lines)
    assert any(line.startswith("일목 전환선 12.00") for line in lines)
    # 봉은 UTC 자정이라 뉴욕 날짜로는 전날이다
    assert texts[0] == "[SOXL] RSI 매수\nRSI 28.00 (30 이하)\n일봉 2026-10-20 종가 50.00 USD"


def test_rsi_sell_and_no_ichimoku_sell(monkeypatch):
    _fake_indicators(monkeypatch, rsi_value=71.0, macd_buy=False, cloud=False)
    result = evaluate("SOXL", [_candle(50)] * 80)
    assert [item.key for item in result.fired] == ["rsi_sell"]
    assert alert_text(SYSTEM, result, result.fired[0], SYSTEM.defaults()).startswith("[SOXL] RSI 매도")
    assert any(line == "MACD 계산 불가 (일봉 부족)" for line in log_lines(SYSTEM, result))
    unavailable = [item for item in result.conditions if item.reason is not None]
    assert {item.key for item in unavailable} == {"macd_buy", "macd_sell", "ichimoku_buy", "fujimoto_buy"}


def test_user_threshold_changes_the_verdict(monkeypatch):
    _fake_indicators(monkeypatch, rsi_value=35.0, macd_buy=False, cloud=False)
    candles = [_candle(50)] * 80
    assert evaluate("SOXL", candles).fired == ()
    loosened = evaluate("SOXL", candles, {"rsi_buy": 40})
    assert [item.key for item in loosened.fired] == ["rsi_buy"]


def _flat_then_drop(flat_days: int) -> list[Candle]:
    """며칠 같은 값을 유지하다가 마지막 날 떨어지는 일봉을 만든다. 떨어진 날 RSI는 0이고, 그 전날은 100(손실 없음)이거나 계산할 수 없다."""
    return [_candle(50.0)] * flat_days + [_candle(40.0)]


def test_check_marks_a_condition_that_was_off_yesterday_as_new():
    result = SYSTEM.check("SOXL", _flat_then_drop(15))
    rsi_buy = next(item for item in result.conditions if item.key == "rsi_buy")
    assert rsi_buy.fired is True
    assert rsi_buy.fired_previous is False
    assert [item.key for item in result.newly_fired] == ["rsi_buy"]


def test_check_marks_a_condition_that_was_on_yesterday_as_ongoing():
    candles = [_candle(100.0 - day) for day in range(1, 21)]  # 매일 내려가면 어제도 오늘도 RSI 0
    result = SYSTEM.check("SOXL", candles)
    rsi_buy = next(item for item in result.conditions if item.key == "rsi_buy")
    assert rsi_buy.fired is True and rsi_buy.fired_previous is True
    assert rsi_buy.newly is False
    assert result.newly_fired == ()
    assert [item.key for item in result.fired] == ["rsi_buy"]


def test_check_treats_unknown_yesterday_as_new():
    result = SYSTEM.check("SOXL", _flat_then_drop(14))  # 어제는 일봉 14개라 RSI 계산 불가
    rsi_buy = next(item for item in result.conditions if item.key == "rsi_buy")
    assert rsi_buy.fired is True and rsi_buy.fired_previous is None
    assert rsi_buy.newly is True


def test_system_declares_parameters_and_conditions():
    assert SYSTEM.defaults()["rsi_period"] == 14
    assert SYSTEM.resolve({"rsi_buy": 25, "unknown": 1})["rsi_buy"] == 25
    assert "unknown" not in SYSTEM.resolve({"unknown": 1})
    assert [item.key for item in SYSTEM.conditions] == [
        "rsi_buy",
        "rsi_sell",
        "macd_buy",
        "macd_sell",
        "ichimoku_buy",
        "fujimoto_buy",
    ]
    assert [item.key for item in SYSTEM.indicators] == ["rsi", "macd", "ichimoku", "sequence"]
    assert {SYSTEM.condition(item.key).indicator for item in SYSTEM.conditions} == {
        "rsi",
        "macd",
        "ichimoku",
        "sequence",
    }
    assert SYSTEM.defaults()["sequence_window"] == 20


def test_in_sequence_requires_rsi_then_macd_then_ichimoku_today():
    from signals.domain.checking.chart.fujimoto import in_sequence

    # RSI가 3일째, MACD가 그 뒤 5일째, 오늘 일목 → 순서 맞음
    assert in_sequence([0, 0, 1, 0, 0, 0, 0], [0, 0, 0, 0, 1, 0, 0], True) == (True, 1, 1)
    # MACD가 RSI보다 먼저만 켜졌으면 순서 아님
    assert in_sequence([0, 0, 0, 0, 1, 0, 0], [0, 1, 0, 0, 0, 0, 0], True) == (False, 1, 0)
    # 같은 날 셋 다 켜져도 순서가 맞는 것으로 본다
    assert in_sequence([0, 0, 0, 0, 0, 0, 1], [0, 0, 0, 0, 0, 0, 1], True) == (True, 1, 1)
    # 오늘 일목이 아니면 아님
    assert in_sequence([1, 0, 0], [0, 1, 0], False) == (False, 1, 1)
    # RSI가 창 안에 없으면 아님
    assert in_sequence([0, 0, 0], [1, 1, 1], True) == (False, 0, 0)


def test_sequence_window_is_a_user_parameter(monkeypatch):
    """창을 1일로 좁히면 오늘 RSI·MACD·일목이 모두 켜진 날만 종합 매수로 본다."""
    _fake_indicators(monkeypatch, rsi_value=28.0)
    candles = [_candle(50)] * 80
    wide = evaluate("SOXL", candles)
    narrow = evaluate("SOXL", candles, {"sequence_window": 1})
    assert next(item for item in wide.fired if item.key == "fujimoto_buy").values["rsi_days"] == 20
    assert next(item for item in narrow.fired if item.key == "fujimoto_buy").values["rsi_days"] == 1
