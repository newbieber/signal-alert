"""개발용 측정. 과거 일봉으로 날마다 판정을 다시 돌려 "조건이 처음 켜진 뒤 N일 수익률·적중률"을 센다.

조건을 고칠 때 "알림이 몇 번 줄었나, 맞는 비율이 올랐나"를 숫자로 보려는 도구다.
사용자에게 보이는 채점(plan.md 부록 A, 추후 개발)이 아니다. 목표·기한·손절선을 받지 않고 DB에도 남기지 않는다.

세는 법
- 날마다 그날까지의 봉으로 System.check를 돌린다. 켜진 날(fired)과 처음 켜진 날(newly)을 따로 센다.
  둘의 차이가 "처음 켜진 날만 알림"으로 줄어드는 알림 수다.
- 처음 켜진 날마다 매수가는 **다음 거래일 시가**로 잡는다(부록 A 2번과 같다. 장이 끝난 뒤 검사하므로 그날 종가에는 살 수 없다).
- N일 뒤 종가에 판 것으로 보고 수익률을 계산한다. 매도 조건은 "내렸으면 맞다"이므로 부호를 뒤집어 같은 잣대로 본다.
- 그 방향 수익률이 0보다 크면 적중으로 센다. 뒤에 봉이 N개 없으면 그 기간은 세지 않는다.

한계: 시세 출처가 일봉 200개만 주면 표본이 수십 개를 넘기 어렵다. 일봉 길이는 가리지 않으므로 5년치가 오면 그대로 쓴다.
"""

from dataclasses import dataclass
from datetime import date

from signals.domain.checking.market import Candle, market_of
from signals.domain.checking.system import Params, System

DEFAULT_HORIZONS = (5, 10, 20)


@dataclass(frozen=True)
class HorizonStat:
    """N일 뒤 결과. count는 N일 뒤 봉이 있어서 셀 수 있었던 신호 수다."""

    horizon: int
    count: int
    hits: int
    mean_return: float | None

    @property
    def hit_rate(self) -> float | None:
        return None if self.count == 0 else self.hits / self.count


@dataclass(frozen=True)
class ConditionStat:
    key: str
    side: str
    name: str
    fired_days: int
    new_days: int
    horizons: tuple[HorizonStat, ...]


@dataclass(frozen=True)
class Measurement:
    symbol: str
    system_key: str
    system_name: str
    days: int
    first_session: date | None
    last_session: date | None
    conditions: tuple[ConditionStat, ...]


def _direction_return(side: str, bought: float, sold: float) -> float:
    change = sold / bought - 1.0
    return change if side == "buy" else -change


def measure(
    system: System,
    symbol: str,
    candles: list[Candle],
    horizons: tuple[int, ...] = DEFAULT_HORIZONS,
    overrides: Params | None = None,
) -> Measurement:
    """candles에는 장이 끝난 봉만 오래된 순으로 넣는다. 둘째 봉부터 마지막 봉까지 하루씩 '오늘'로 놓고 판정한다."""
    market = market_of(symbol)
    fired_days: dict[str, int] = {item.key: 0 for item in system.conditions}
    new_days: dict[str, int] = dict(fired_days)
    returns: dict[str, dict[int, list[float]]] = {item.key: {h: [] for h in horizons} for item in system.conditions}

    for today in range(1, len(candles)):
        result = system.check(symbol, candles[: today + 1], overrides)
        for item in result.conditions:
            if not item.fired:
                continue
            fired_days[item.key] += 1
            if not item.newly:
                continue
            new_days[item.key] += 1
            if today + 1 >= len(candles):
                continue
            bought = candles[today + 1].open
            for horizon in horizons:
                exit_index = today + horizon
                if exit_index >= len(candles):
                    continue
                returns[item.key][horizon].append(_direction_return(item.side, bought, candles[exit_index].close))

    stats = tuple(
        ConditionStat(
            key=condition.key,
            side=condition.side,
            name=condition.name,
            fired_days=fired_days[condition.key],
            new_days=new_days[condition.key],
            horizons=tuple(_horizon_stat(horizon, returns[condition.key][horizon]) for horizon in horizons),
        )
        for condition in system.conditions
    )
    sessions = [candle.session_date(market) for candle in candles]
    return Measurement(
        symbol=symbol,
        system_key=system.key,
        system_name=system.name,
        days=max(0, len(candles) - 1),
        first_session=sessions[1] if len(sessions) > 1 else None,
        last_session=sessions[-1] if sessions else None,
        conditions=stats,
    )


def _horizon_stat(horizon: int, values: list[float]) -> HorizonStat:
    if not values:
        return HorizonStat(horizon, 0, 0, None)
    return HorizonStat(horizon, len(values), sum(1 for value in values if value > 0), sum(values) / len(values))


def table_lines(measurement: Measurement) -> list[str]:
    """터미널에 출력할 표를 만든다. 조건마다 한 줄이고, 기간마다 '적중/표본 평균%'를 적는다."""
    if measurement.first_session is None or measurement.last_session is None:
        return [f"{measurement.symbol} {measurement.system_name}: 측정할 일봉이 없습니다."]
    head = (
        f"{measurement.symbol} {measurement.system_name} "
        f"{measurement.first_session.isoformat()}~{measurement.last_session.isoformat()} {measurement.days}일"
    )
    lines = [
        head,
        "조건 | 켜진 날 | 처음 켜진 날 | "
        + " | ".join(f"{h.horizon}일 뒤" for h in measurement.conditions[0].horizons),
    ]
    for condition in measurement.conditions:
        cells = [condition.name, str(condition.fired_days), str(condition.new_days)]
        for stat in condition.horizons:
            if stat.count == 0 or stat.mean_return is None:
                cells.append("-")
            else:
                cells.append(f"{stat.hits}/{stat.count} {stat.mean_return * 100:+.1f}%")
        lines.append(" | ".join(cells))
    return lines
