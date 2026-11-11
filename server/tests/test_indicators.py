import pytest

from signals.domain.checking.indicators import MacdReading, ema_series, ichimoku, macd, rsi


def test_rsi_wilder_period_3():
    # 차이는 +1, +1, -1, -1이다. 첫 3개를 평균한 뒤 와일더 방식으로 한 번 더 평활한다.
    value = rsi([10, 11, 12, 11, 10], period=3)
    assert value == pytest.approx(44.4444444444)


def test_rsi_is_100_when_price_only_rises():
    assert rsi([1, 2, 3, 4, 5], period=3) == 100


def test_ema_seeds_with_simple_average():
    series = ema_series([1, 2, 3, 4, 5, 6], period=3)
    assert series[:3] == [None, None, 2]
    assert series[3] == 3
    assert series[4] == 4
    assert series[5] == 5


def test_macd_line_is_above_signal_when_the_rise_speeds_up():
    closes = [1.05**index for index in range(80)]
    reading = macd(closes)
    assert reading is not None
    assert reading.dif > reading.signal
    assert reading.buy


def test_macd_buy_and_sell_flags():
    rising = MacdReading(dif=2, signal=1, dif_previous=1.5)
    assert rising.buy
    assert not rising.sell
    falling = MacdReading(dif=1, signal=2, dif_previous=1.5)
    assert falling.sell
    assert not falling.buy
    flat_above = MacdReading(dif=2, signal=1, dif_previous=2)
    assert not flat_above.buy
    assert not flat_above.sell


def test_ichimoku_buy_when_price_clears_a_flat_base():
    size = 80
    highs = [100.0] * size
    lows = [100.0] * size
    closes = [100.0] * size
    for offset, price in enumerate(range(110, 119)):
        index = size - 9 + offset
        highs[index] = float(price)
        lows[index] = float(price) - 1
        closes[index] = float(price) - 0.5
    reading = ichimoku(highs, lows, closes)
    assert reading is not None
    assert reading.buy


def test_ichimoku_is_not_buy_when_price_is_flat():
    size = 80
    flat = [100.0] * size
    reading = ichimoku(flat, flat, flat)
    assert reading is not None
    assert not reading.buy
