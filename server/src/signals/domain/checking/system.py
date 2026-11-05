"""한 사람의 매매법. 바꿀 수 있는 수치와 조건을 선언하고, 판정 함수가 있으면 그날 봉으로 켠다.

판정 결과는 글이 아니라 구조다. 글은 report.py가 만든다. 차트, 사람마다 다른 수치,
조건별 알림 켜기·끄기, "처음 켜진 날만 알림"이 모두 이 구조를 읽는다.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date

from signals.domain.checking.market import Candle

Side = str  # "buy" | "sell"


@dataclass(frozen=True)
class Parameter:
    """사용자가 바꿀 수 있는 수치 하나. 기본값은 그 사람의 조건이다."""

    key: str
    name: str
    default: float
    minimum: float | None = None


@dataclass(frozen=True)
class Condition:
    """알림을 받을지 고를 수 있는 조건 하나."""

    key: str
    side: Side
    name: str


@dataclass(frozen=True)
class ConditionResult:
    """그날 봉에서 조건 하나를 본 결과. 계산할 수 없으면 fired는 False고 reason에 이유가 있다."""

    key: str
    side: Side
    fired: bool
    values: Mapping[str, float] = field(default_factory=dict)
    reason: str | None = None


@dataclass(frozen=True)
class Evaluation:
    """한 종목을 끝난 봉으로 본 결과."""

    symbol: str
    session: date | None
    close: float | None
    currency: str | None
    conditions: tuple[ConditionResult, ...]

    @property
    def fired(self) -> tuple[ConditionResult, ...]:
        return tuple(item for item in self.conditions if item.fired)


Params = Mapping[str, float]
Evaluate = Callable[[str, list[Candle], Params | None], Evaluation]


@dataclass(frozen=True)
class System:
    group: str
    key: str
    name: str
    parameters: tuple[Parameter, ...] = ()
    conditions: tuple[Condition, ...] = ()
    evaluate: Evaluate | None = None

    def defaults(self) -> dict[str, float]:
        return {item.key: item.default for item in self.parameters}

    def resolve(self, overrides: Params | None) -> dict[str, float]:
        """기본값 위에 사용자가 바꾼 값만 덮는다. 모르는 키는 무시한다."""
        values = self.defaults()
        for key, value in (overrides or {}).items():
            if key in values:
                values[key] = value
        return values


def pending(group: str, key: str, name: str) -> System:
    """규칙은 아직 없다. 폴더에 이름만 둔다."""
    return System(group=group, key=key, name=name)
