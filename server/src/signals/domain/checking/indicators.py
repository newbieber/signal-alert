"""RSI, MACD, 일목균형표를 계산한다. 입력은 오래된 봉이 앞에 오도록 정렬돼 있어야 한다."""

from dataclasses import dataclass


def rsi(closes: list[float], period: int = 14) -> float | None:
    """와일더 방식 RSI. 평균 손실이 0이면 100을 돌려준다."""
    if period < 1 or len(closes) < period + 1:
        return None
    gains: list[float] = []
    losses: list[float] = []
    for prev, close in zip(closes, closes[1:], strict=False):
        change = close - prev
        gains.append(max(change, 0.0))
        losses.append(max(-change, 0.0))
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period
    for gain, loss in zip(gains[period:], losses[period:], strict=True):
        avg_gain = (avg_gain * (period - 1) + gain) / period
        avg_loss = (avg_loss * (period - 1) + loss) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return 100.0 - (100.0 / (1.0 + rs))


def ema_series(values: list[float], period: int) -> list[float | None]:
    """첫 값은 period개 봉의 단순평균이고, 그 뒤로는 지수이동평균이다."""
    out: list[float | None] = [None] * len(values)
    if period < 1 or len(values) < period:
        return out
    prev = sum(values[:period]) / period
    out[period - 1] = prev
    weight = 2.0 / (period + 1)
    for index in range(period, len(values)):
        prev = values[index] * weight + prev * (1.0 - weight)
        out[index] = prev
    return out


@dataclass(frozen=True)
class MacdReading:
    dif: float
    signal: float
    dif_previous: float

    @property
    def buy(self) -> bool:
        """MACD선이 시그널선 위에 있고 어제 MACD선보다 높으면 True."""
        return self.dif > self.signal and self.dif > self.dif_previous

    @property
    def sell(self) -> bool:
        """MACD선이 어제보다 낮고 시그널선이 MACD선 위에 있으면 True."""
        return self.dif < self.dif_previous and self.signal > self.dif


def macd(closes: list[float], fast: int = 12, slow: int = 26, signal_period: int = 9) -> MacdReading | None:
    if fast >= slow:
        return None
    fast_ema = ema_series(closes, fast)
    slow_ema = ema_series(closes, slow)
    dif_values = [
        fast_value - slow_value
        for fast_value, slow_value in zip(fast_ema, slow_ema, strict=True)
        if fast_value is not None and slow_value is not None
    ]
    if len(dif_values) < signal_period + 1:
        return None
    signal_line = ema_series(dif_values, signal_period)
    latest_signal = signal_line[-1]
    if latest_signal is None:
        return None
    return MacdReading(
        dif=dif_values[-1],
        signal=latest_signal,
        dif_previous=dif_values[-2],
    )


def _midpoint(highs: list[float], lows: list[float], end: int, period: int) -> float | None:
    start = end - period + 1
    if start < 0:
        return None
    return (max(highs[start : end + 1]) + min(lows[start : end + 1])) / 2


@dataclass(frozen=True)
class IchimokuReading:
    tenkan: float
    kijun: float
    close: float
    cloud_top: float
    high_26_ago: float

    @property
    def buy(self) -> bool:
        """삼역호전이면 True. 후행선이 캔들 위에 있다는 것은 오늘 종가가 26일 전 고가보다 높다는 뜻이다."""
        return self.tenkan > self.kijun and self.close > self.cloud_top and self.close > self.high_26_ago


def ichimoku(
    highs: list[float],
    lows: list[float],
    closes: list[float],
    tenkan_period: int = 9,
    kijun_period: int = 26,
    span_b_period: int = 52,
) -> IchimokuReading | None:
    """오늘 위치에 그려지는 구름은 26일 전에 계산한 선행스팬이다."""
    if not (len(highs) == len(lows) == len(closes)):
        return None
    today = len(closes) - 1
    past = today - kijun_period
    if past < span_b_period - 1:
        return None
    tenkan_past = _midpoint(highs, lows, past, tenkan_period)
    kijun_past = _midpoint(highs, lows, past, kijun_period)
    span_b = _midpoint(highs, lows, past, span_b_period)
    tenkan_now = _midpoint(highs, lows, today, tenkan_period)
    kijun_now = _midpoint(highs, lows, today, kijun_period)
    if None in (tenkan_past, kijun_past, span_b, tenkan_now, kijun_now):
        return None
    assert tenkan_past is not None and kijun_past is not None and span_b is not None
    assert tenkan_now is not None and kijun_now is not None
    return IchimokuReading(
        tenkan=tenkan_now,
        kijun=kijun_now,
        close=closes[today],
        cloud_top=max((tenkan_past + kijun_past) / 2, span_b),
        high_26_ago=highs[past],
    )
