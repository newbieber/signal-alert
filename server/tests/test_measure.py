"""개발용 측정. 처음 켜진 날만 세고, 산 값은 다음 날 시가, N일 뒤 종가로 수익률을 낸다."""

import asyncio
from datetime import datetime, timedelta, timezone

from signals.domain.checking.chart.fujimoto import SYSTEM
from signals.domain.checking.market import Candle
from signals.domain.checking.measure import measure, table_lines
from signals.repositories.base import MarketDataError
from signals.services.measure_service import run_measure

START = datetime(2026, 1, 5, tzinfo=timezone.utc)


def _candles(closes: list[float], opens: list[float] | None = None) -> list[Candle]:
    opens = closes if opens is None else opens
    return [
        Candle(
            timestamp=START + timedelta(days=index),
            open=opens[index],
            high=max(opens[index], close),
            low=min(opens[index], close),
            close=close,
            volume=1,
            currency="USD",
        )
        for index, close in enumerate(closes)
    ]


def _stat(result, key: str):
    return next(item for item in result.conditions if item.key == key)


def test_rsi_buy_fires_once_then_price_recovers():
    # 15일 같다가 16일째 떨어지면 그날 RSI 0으로 처음 켜진다. 그 뒤 25일 오른다.
    closes = [50.0] * 15 + [40.0] + [41.0 + day for day in range(25)]
    candles = _candles(closes)
    result = measure(SYSTEM, "SOXL", candles, horizons=(5, 20))
    rsi_buy = _stat(result, "rsi_buy")
    assert rsi_buy.new_days == 1
    assert rsi_buy.fired_days >= 1
    bought = candles[16].open  # 켜진 날(15) 다음 날 시가
    five = rsi_buy.horizons[0]
    assert five.count == 1 and five.hits == 1
    assert five.mean_return == candles[15 + 5].close / bought - 1.0
    twenty = rsi_buy.horizons[1]
    assert twenty.count == 1 and twenty.hits == 1
    assert twenty.mean_return == candles[15 + 20].close / bought - 1.0


def test_ongoing_days_count_as_fired_but_not_new():
    closes = [100.0 - day for day in range(1, 41)]  # 매일 내려가면 RSI 0이 계속
    result = measure(SYSTEM, "SOXL", _candles(closes))
    rsi_buy = _stat(result, "rsi_buy")
    assert rsi_buy.new_days == 1
    assert rsi_buy.fired_days > rsi_buy.new_days


def test_sell_condition_hits_when_price_falls():
    # 15일 같다가 올라서 RSI 100(매도) → 그 뒤 내려가면 매도 적중
    closes = [50.0] * 15 + [60.0] + [59.0 - day for day in range(25)]
    result = measure(SYSTEM, "SOXL", _candles(closes), horizons=(5,))
    rsi_sell = _stat(result, "rsi_sell")
    assert rsi_sell.new_days == 1
    five = rsi_sell.horizons[0]
    assert five.count == 1 and five.hits == 1
    assert five.mean_return is not None and five.mean_return > 0


def test_signal_without_enough_future_is_counted_but_not_scored():
    closes = [50.0] * 15 + [40.0, 41.0, 42.0]  # 켜진 뒤 봉이 3개뿐
    result = measure(SYSTEM, "SOXL", _candles(closes), horizons=(5,))
    rsi_buy = _stat(result, "rsi_buy")
    assert rsi_buy.new_days == 1
    assert rsi_buy.horizons[0].count == 0
    assert rsi_buy.horizons[0].hit_rate is None


def test_table_has_a_row_per_condition():
    closes = [50.0] * 15 + [40.0] + [41.0 + day for day in range(25)]
    lines = table_lines(measure(SYSTEM, "SOXL", _candles(closes), horizons=(5, 20)))
    assert lines[0].startswith("SOXL 후지모토 시게루 ")
    assert lines[1] == "조건 | 켜진 날 | 처음 켜진 날 | 5일 뒤 | 20일 뒤"
    assert len(lines) == 2 + len(SYSTEM.conditions)
    assert lines[2].startswith("RSI 매수 | ")
    assert "1/1 +" in lines[2]


def test_empty_candles_give_one_line():
    lines = table_lines(measure(SYSTEM, "SOXL", []))
    assert lines == ["SOXL 후지모토 시게루: 측정할 일봉이 없습니다."]


class FakeMarketData:
    def __init__(self, failing: set[str] = frozenset()) -> None:
        self._failing = failing

    async def fetch_daily(self, symbol: str, count: int = 200) -> list[Candle]:
        if symbol in self._failing:
            raise MarketDataError("연결 실패")
        return _candles([50.0] * 15 + [40.0] + [41.0 + day for day in range(25)])


def test_measure_service_prints_a_table_per_symbol_and_skips_failures():
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    lines = asyncio.run(run_measure(("SOXL", "005930"), now, lambda _: None, FakeMarketData(failing={"005930"})))
    assert lines[0].startswith("SOXL 후지모토 시게루 ")
    assert "005930 시세 실패: 연결 실패" in lines
