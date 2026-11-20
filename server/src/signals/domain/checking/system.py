"""한 사람의 매매법을 정의한다. 바꿀 수 있는 수치·지표·조건을 선언하고, 판정 함수가 있으면 그날 봉으로 조건을 판정한다.

판정 결과는 문장 대신 구조화된 데이터로 돌려주고, 문장은 report.py가 만든다. 차트, 사람마다 다른 수치,
조건별 알림 켜기·끄기, "처음 켜진 날만 알림"이 모두 이 데이터를 읽는다.

글 틀(Indicator.reading, Condition.detail)은 매매법이 선언하고, report.py는 그 틀에 숫자만 채운다.
그래서 새 매매법을 붙여도 report.py는 고칠 필요가 없다.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import date
from enum import StrEnum

from signals.domain.checking.market import Candle

Side = str  # "buy" | "sell"


class Kind(StrEnum):
    """수치의 종류 (server/docs/method-parameters.md "수치의 종류"). 저장할 때 확인하는 방법이 종류마다 다르다."""

    INTEGER = "integer"  # 기간·일수·개월·봉
    NUMBER = "number"  # 배수·문턱·계수
    RATIO = "ratio"  # 비율. 0.08 = 8% (API 계약 conventions 7번: 1 = 100%). 화면에서만 %로 보인다
    CHOICE = "choice"  # 정해진 값 중 하나 (종가/고가 등)
    TOGGLE = "toggle"  # 켜기·끄기


Value = float | int | str | bool


@dataclass(frozen=True)
class Parameter:
    """사용자가 바꿀 수 있는 수치 하나. 기본값은 그 트레이더가 정한 조건을 따른다.

    한 수치만 보고 확인할 수 있는 것(종류, 최소·최대, 선택지)은 여기에 적는다.
    두 수치를 같이 봐야 하는 것(빠른 선 < 느린 선)은 System.rules에 적는다.
    """

    key: str
    name: str
    default: Value
    minimum: float | None = None
    maximum: float | None = None
    kind: Kind = Kind.NUMBER
    unit: str = ""  # 화면 표시용: "일", "배", "σ". 비율은 kind가 정한다
    choices: tuple[tuple[str, str], ...] = ()  # CHOICE일 때 (저장 값, 보이는 이름)


@dataclass(frozen=True)
class LessThan:
    """smaller 수치가 larger 수치보다 작아야 한다 (예: MACD 빠른 선 < 느린 선, RSI 매수 기준 < 매도 기준)."""

    smaller: str
    larger: str


@dataclass(frozen=True)
class Indicator:
    """날마다 계산해 로그에 찍고 차트에 그릴 지표 하나.

    reading은 값 이름을 중괄호로 감싼 글 틀이다. 예: "{rsi:.2f}". 값은 ConditionResult.values에서 가져온다.
    """

    key: str
    name: str
    reading: str


@dataclass(frozen=True)
class Condition:
    """사용자가 알림을 켜고 끌 수 있는 조건 하나.

    indicator에는 이 조건이 참조하는 Indicator.key를 넣는다. detail은 알림 본문 틀이며, 값 이름과
    수치(Parameter) 이름을 모두 중괄호로 넣을 수 있다. 예: "RSI {rsi:.2f} ({rsi_buy:g} 이하)".
    """

    key: str
    side: Side
    name: str
    indicator: str
    detail: str


@dataclass(frozen=True)
class ConditionResult:
    """그날 봉으로 조건 하나를 판정한 결과. 계산할 수 없으면 fired를 False로 두고 reason에 이유를 적는다.

    fired_previous는 어제 봉까지로 판정했을 때 켜져 있었는지를 담는다. 어제 판정을 계산할 수 없었으면 None이다.
    """

    key: str
    side: Side
    fired: bool
    values: Mapping[str, float] = field(default_factory=dict)
    reason: str | None = None
    fired_previous: bool | None = None

    @property
    def newly(self) -> bool:
        """오늘 켜졌고 어제는 꺼져 있었으면 True. 어제 상태를 모르면 처음 켜진 것으로 본다."""
        return self.fired and not self.fired_previous


@dataclass(frozen=True)
class Evaluation:
    """한 종목을 장이 끝난 봉으로 판정한 결과."""

    symbol: str
    session: date | None
    close: float | None
    currency: str | None
    conditions: tuple[ConditionResult, ...]

    @property
    def fired(self) -> tuple[ConditionResult, ...]:
        return tuple(item for item in self.conditions if item.fired)

    @property
    def newly_fired(self) -> tuple[ConditionResult, ...]:
        return tuple(item for item in self.conditions if item.newly)


Params = Mapping[str, Value]
Evaluate = Callable[[str, list[Candle], Params | None], Evaluation]


@dataclass(frozen=True)
class System:
    group: str
    key: str
    name: str
    parameters: tuple[Parameter, ...] = ()
    # 수치 사이의 관계. 확인은 기본값 위에 바꾼 값을 덮은 "최종 수치"로 한다 (domain/checking/settings.py).
    rules: tuple[LessThan, ...] = ()
    indicators: tuple[Indicator, ...] = ()
    conditions: tuple[Condition, ...] = ()
    evaluate: Evaluate | None = None

    def defaults(self) -> dict[str, Value]:
        return {item.key: item.default for item in self.parameters}

    def resolve(self, overrides: Params | None) -> dict[str, Value]:
        """기본값 위에 사용자가 바꾼 값만 덮는다. 모르는 키는 무시한다."""
        values = self.defaults()
        for key, value in (overrides or {}).items():
            if key in values:
                values[key] = value
        return values

    def condition(self, key: str) -> Condition:
        for item in self.conditions:
            if item.key == key:
                return item
        raise KeyError(key)

    def indicator(self, key: str) -> Indicator:
        for item in self.indicators:
            if item.key == key:
                return item
        raise KeyError(key)

    def check(self, symbol: str, candles: list[Candle], overrides: Params | None = None) -> Evaluation:
        """오늘 봉으로 판정하고, 어제 봉까지로 한 번 더 판정해 fired_previous를 채운다.

        evaluate는 마지막 봉만 보므로 마지막 봉을 뺀 목록을 다시 넣으면 어제 판정이 된다.
        """
        if self.evaluate is None:
            raise ValueError(f"{self.name}에는 아직 판정 규칙이 없다.")
        today = self.evaluate(symbol, candles, overrides)
        if len(candles) < 2:
            return today
        yesterday = {
            item.key: item.fired
            for item in self.evaluate(symbol, candles[:-1], overrides).conditions
            if item.reason is None
        }
        conditions = tuple(replace(item, fired_previous=yesterday.get(item.key)) for item in today.conditions)
        return replace(today, conditions=conditions)


def pending(group: str, key: str, name: str) -> System:
    """판정 규칙이 아직 없는 매매법을 만든다. 폴더에 이름만 등록해 둔다."""
    return System(group=group, key=key, name=name)
