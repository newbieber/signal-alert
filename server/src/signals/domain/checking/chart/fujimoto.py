"""후지모토 시게루. RSI → MACD → 일목 순서로 그날 봉을 판정한다.

조건 다섯 개(RSI 매수·매도, MACD 매수·매도, 일목 매수)는 지표마다 따로 판정한다.
여기에 "종합 매수"(fujimoto_buy)가 하나 더 있다. 후지모토는 RSI → MACD → 일목 순서로 나눠 사므로,
최근 N일(sequence_window, 기본 20) 안에 RSI 매수가 켜진 날이 있고, 그 날 이후에 MACD 매수가 켜진 날이 있고,
오늘 일목 매수가 켜져 있으면 종합 매수다. 셋이 같은 날이어도 순서대로 켜진 것으로 본다. N은 사용자가 바꿀 수 있다.

바꿀 수 있는 수치(기본값, 범위)
- RSI 기간 14일(2~100), RSI 매수 30 이하(1~99), RSI 매도 70 이상(1~99). 매수 기준 < 매도 기준.
- MACD 빠른 선 12일(2~100), 느린 선 26일(2~100), 시그널 9일(2~50). 빠른 선 < 느린 선.
- 일목 전환선 9일(2~60), 기준선 26일(2~60), 선행스팬 B 52일(2~120). 전환선 < 기준선 < 선행스팬 B.
  앞뒤 이동은 따로 두지 않고 기준선 값을 쓴다(hosoda.py는 따로 둔다). 후행 비교는 26일 전 고가다.
- 종합 매수 창 20일(1~60).
최대값은 매일 검사가 읽는 일봉 200개 안에서 계산이 끝나게 잡았다. 사람이 바꾼 값은 저장 전에
domain/checking/settings.py가 확인한다 (2026-11-20, ADR-0028).

여기서는 계산만 하고 문장은 만들지 않는다. 다만 문장의 틀(지표 읽기, 조건 설명)은 아래 INDICATORS·CONDITIONS에
선언하고, 틀에 숫자를 채우는 일은 report.py가 맡는다.
"""

from signals.domain.checking.indicators import ichimoku, macd, rsi
from signals.domain.checking.market import Candle, market_of
from signals.domain.checking.system import (
    Condition,
    ConditionResult,
    Evaluation,
    Indicator,
    Kind,
    LessThan,
    Parameter,
    Params,
    System,
)

# 최대값은 매일 검사가 읽는 일봉 200개 안에서 계산이 끝나게 잡았다.
# MACD는 느린 선 + 시그널, 일목은 선행스팬 B + 기준선(앞뒤 이동)만큼 일봉이 있어야 한다.
PARAMETERS = (
    Parameter("rsi_period", "RSI 기간", 14, minimum=2, maximum=100, kind=Kind.INTEGER, unit="일"),
    Parameter("rsi_buy", "RSI 매수, 이 값 이하", 30, minimum=1, maximum=99, kind=Kind.NUMBER),
    Parameter("rsi_sell", "RSI 매도, 이 값 이상", 70, minimum=1, maximum=99, kind=Kind.NUMBER),
    Parameter("macd_fast", "MACD 빠른 선", 12, minimum=2, maximum=100, kind=Kind.INTEGER, unit="일"),
    Parameter("macd_slow", "MACD 느린 선", 26, minimum=2, maximum=100, kind=Kind.INTEGER, unit="일"),
    Parameter("macd_signal", "MACD 시그널", 9, minimum=2, maximum=50, kind=Kind.INTEGER, unit="일"),
    Parameter("tenkan", "일목 전환선", 9, minimum=2, maximum=60, kind=Kind.INTEGER, unit="일"),
    Parameter("kijun", "일목 기준선", 26, minimum=2, maximum=60, kind=Kind.INTEGER, unit="일"),
    Parameter("span_b", "일목 선행스팬 B", 52, minimum=2, maximum=120, kind=Kind.INTEGER, unit="일"),
    Parameter(
        "sequence_window",
        "종합 매수 창(일), RSI → MACD → 일목이 이 안에",
        20,
        minimum=1,
        maximum=60,
        kind=Kind.INTEGER,
        unit="일",
    ),
)

RULES = (
    LessThan("rsi_buy", "rsi_sell"),
    LessThan("macd_fast", "macd_slow"),
    LessThan("tenkan", "kijun"),
    LessThan("kijun", "span_b"),
)

INDICATORS = (
    Indicator("rsi", "RSI", "{rsi:.2f}"),
    Indicator("macd", "MACD", "선 {dif:.2f} 시그널 {signal:.2f} 어제 선 {dif_previous:.2f}"),
    Indicator(
        "ichimoku",
        "일목",
        "전환선 {tenkan:.2f} 기준선 {kijun:.2f} 구름상단 {cloud_top:.2f} 26일전고가 {high_26_ago:.2f}",
    ),
    Indicator(
        "sequence",
        "순서",
        "최근 {window:.0f}일 RSI 매수 {rsi_days:.0f}일, 그 뒤 MACD 매수 {macd_days_after:.0f}일, 오늘 일목 {ichimoku_today:.0f}",
    ),
)

_MACD_DETAIL = "MACD선 {dif:.2f}, 시그널선 {signal:.2f}, 어제 MACD선 {dif_previous:.2f}"

CONDITIONS = (
    Condition("rsi_buy", "buy", "RSI 매수", "rsi", "RSI {rsi:.2f} ({rsi_buy:g} 이하)"),
    Condition("rsi_sell", "sell", "RSI 매도", "rsi", "RSI {rsi:.2f} ({rsi_sell:g} 이상)"),
    Condition("macd_buy", "buy", "MACD 매수", "macd", f"{_MACD_DETAIL}\n선이 시그널 위에 있고 어제보다 높음"),
    Condition("macd_sell", "sell", "MACD 매도", "macd", f"{_MACD_DETAIL}\n선이 어제보다 낮고 시그널이 선 위에 있음"),
    Condition(
        "ichimoku_buy",
        "buy",
        "일목 매수",
        "ichimoku",
        "전환선 {tenkan:.2f} > 기준선 {kijun:.2f}, 종가 {close:.2f} > 구름상단 {cloud_top:.2f}, "
        "종가 > 26일 전 고가 {high_26_ago:.2f}",
    ),
    Condition(
        "fujimoto_buy",
        "buy",
        "종합 매수",
        "sequence",
        "최근 {sequence_window:g}일 안에 RSI 매수 {rsi_days:.0f}일 → 그 뒤 MACD 매수 {macd_days_after:.0f}일 → 오늘 일목 매수\n"
        "RSI, MACD, 일목이 순서대로 켜졌음",
    ),
)

TOO_FEW = "일봉 부족"


def _unavailable(*keys: tuple[str, str]) -> list[ConditionResult]:
    return [ConditionResult(key, side, False, reason=TOO_FEW) for key, side in keys]


def _stage_days(closes: list[float], p: Params, window: int) -> tuple[list[bool], list[bool]]:
    """최근 window일 동안 날마다 RSI 매수·MACD 매수가 켜져 있었는지 돌려준다. 오래된 날이 앞이고 마지막이 오늘이다.

    날마다 그날까지의 종가로 다시 계산하며, 계산할 수 없는 날은 False로 둔다.
    """
    rsi_days: list[bool] = []
    macd_days: list[bool] = []
    for days_ago in range(window - 1, -1, -1):
        end = len(closes) - days_ago
        if end <= 0:
            rsi_days.append(False)
            macd_days.append(False)
            continue
        part = closes[:end]
        rsi_value = rsi(part, period=int(p["rsi_period"]))
        rsi_days.append(rsi_value is not None and rsi_value <= p["rsi_buy"])
        reading = macd(part, int(p["macd_fast"]), int(p["macd_slow"]), int(p["macd_signal"]))
        macd_days.append(reading is not None and reading.buy)
    return rsi_days, macd_days


def in_sequence(rsi_days: list[bool], macd_days: list[bool], ichimoku_today: bool) -> tuple[bool, int, int]:
    """RSI → MACD → 일목 순서가 맞는지, RSI가 켜진 날 수, 첫 RSI 날 이후 MACD가 켜진 날 수를 돌려준다.

    첫 RSI 매수 날과 같은 날의 MACD도 "그 뒤"로 친다. 셋이 같은 날이어도 순서가 맞는 것으로 본다.
    """
    rsi_count = sum(rsi_days)
    if rsi_count == 0:
        return False, 0, 0
    first_rsi = rsi_days.index(True)
    macd_after = sum(macd_days[first_rsi:])
    return ichimoku_today and macd_after > 0, rsi_count, macd_after


def evaluate(symbol: str, candles: list[Candle], overrides: Params | None = None) -> Evaluation:
    """candles에는 장이 끝난 봉만 오래된 순으로 넣고, overrides에는 사용자가 바꾼 수치만 넣는다."""
    if not candles:
        return Evaluation(symbol, None, None, None, ())
    p = SYSTEM.resolve(overrides)
    latest = candles[-1]
    session = latest.session_date(market_of(symbol))
    closes = [candle.close for candle in candles]
    results: list[ConditionResult] = []

    rsi_value = rsi(closes, period=int(p["rsi_period"]))
    if rsi_value is None:
        results += _unavailable(("rsi_buy", "buy"), ("rsi_sell", "sell"))
    else:
        values = {"rsi": rsi_value}
        results.append(ConditionResult("rsi_buy", "buy", rsi_value <= p["rsi_buy"], values))
        results.append(ConditionResult("rsi_sell", "sell", rsi_value >= p["rsi_sell"], values))

    reading = macd(closes, int(p["macd_fast"]), int(p["macd_slow"]), int(p["macd_signal"]))
    if reading is None:
        results += _unavailable(("macd_buy", "buy"), ("macd_sell", "sell"))
    else:
        values = {"dif": reading.dif, "signal": reading.signal, "dif_previous": reading.dif_previous}
        results.append(ConditionResult("macd_buy", "buy", reading.buy, values))
        results.append(ConditionResult("macd_sell", "sell", reading.sell, values))

    cloud = ichimoku(
        [candle.high for candle in candles],
        [candle.low for candle in candles],
        closes,
        int(p["tenkan"]),
        int(p["kijun"]),
        int(p["span_b"]),
    )
    if cloud is None:
        results += _unavailable(("ichimoku_buy", "buy"), ("fujimoto_buy", "buy"))
        return Evaluation(symbol, session, latest.close, latest.currency, tuple(results))

    values = {
        "tenkan": cloud.tenkan,
        "kijun": cloud.kijun,
        "close": cloud.close,
        "cloud_top": cloud.cloud_top,
        "high_26_ago": cloud.high_26_ago,
    }
    results.append(ConditionResult("ichimoku_buy", "buy", cloud.buy, values))

    window = int(p["sequence_window"])
    rsi_days, macd_days = _stage_days(closes, p, window)
    fired, rsi_count, macd_after = in_sequence(rsi_days, macd_days, cloud.buy)
    sequence_values = {
        "window": float(window),
        "rsi_days": float(rsi_count),
        "macd_days_after": float(macd_after),
        "ichimoku_today": 1.0 if cloud.buy else 0.0,
    }
    results.append(ConditionResult("fujimoto_buy", "buy", fired, sequence_values))

    return Evaluation(symbol, session, latest.close, latest.currency, tuple(results))


SYSTEM = System(
    group="chart",
    key="fujimoto",
    name="후지모토 시게루",
    parameters=PARAMETERS,
    rules=RULES,
    indicators=INDICATORS,
    conditions=CONDITIONS,
    evaluate=evaluate,
)
