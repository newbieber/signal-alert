"""후지모토 시게루. RSI → MACD → 일목 순서로 그날 봉을 본다. 글은 만들지 않는다."""

from signals.domain.checking.indicators import ichimoku, macd, rsi
from signals.domain.checking.market import Candle, market_of
from signals.domain.checking.system import Condition, ConditionResult, Evaluation, Parameter, Params, System

PARAMETERS = (
    Parameter("rsi_period", "RSI 기간", 14, minimum=1),
    Parameter("rsi_buy", "RSI 매수, 이 값 이하", 30, minimum=0),
    Parameter("rsi_sell", "RSI 매도, 이 값 이상", 70, minimum=0),
    Parameter("macd_fast", "MACD 빠른 선", 12, minimum=1),
    Parameter("macd_slow", "MACD 느린 선", 26, minimum=1),
    Parameter("macd_signal", "MACD 시그널", 9, minimum=1),
    Parameter("tenkan", "일목 전환선", 9, minimum=1),
    Parameter("kijun", "일목 기준선", 26, minimum=1),
    Parameter("span_b", "일목 선행스팬 B", 52, minimum=1),
)

CONDITIONS = (
    Condition("rsi_buy", "buy", "RSI 매수"),
    Condition("rsi_sell", "sell", "RSI 매도"),
    Condition("macd_buy", "buy", "MACD 매수"),
    Condition("macd_sell", "sell", "MACD 매도"),
    Condition("ichimoku_buy", "buy", "일목 매수"),
)

TOO_FEW = "일봉 부족"


def _unavailable(*keys: tuple[str, str]) -> list[ConditionResult]:
    return [ConditionResult(key, side, False, reason=TOO_FEW) for key, side in keys]


def evaluate(symbol: str, candles: list[Candle], overrides: Params | None = None) -> Evaluation:
    """candles는 끝난 봉만, 오래된 순. overrides는 사용자가 바꾼 수치만."""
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
        results += _unavailable(("ichimoku_buy", "buy"))
    else:
        values = {
            "tenkan": cloud.tenkan,
            "kijun": cloud.kijun,
            "close": cloud.close,
            "cloud_top": cloud.cloud_top,
            "high_26_ago": cloud.high_26_ago,
        }
        results.append(ConditionResult("ichimoku_buy", "buy", cloud.buy, values))

    return Evaluation(symbol, session, latest.close, latest.currency, tuple(results))


SYSTEM = System(
    group="chart",
    key="fujimoto",
    name="후지모토 시게루",
    parameters=PARAMETERS,
    conditions=CONDITIONS,
    evaluate=evaluate,
)
