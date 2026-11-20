"""사용자가 바꾼 수치를 저장하기 전에 확인한다 (4단계, ADR-0028).

확인은 세 단계다.

1. 모르는 키는 거절한다. 선언에 없는 이름이 JSON으로 저장되면 아무도 읽지 않는 값이 쌓인다.
2. 수치마다: 종류가 맞는지(정수인가, 선택지 안에 있나, 켜기·끄기인가), 최소·최대 안인지.
3. 관계 규칙: 기본값 위에 바꾼 값을 덮은 **최종 수치**로 본다. 바꾼 값만 저장하므로, 사용자가 빠른 선 하나만
   바꿔도 느린 선의 기본값과 비교해야 한다.

서버 저장 API와 화면이 같은 규칙을 쓴다. 문장은 화면에 그대로 보여 줄 한국어다.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from signals.domain.checking.system import Condition, Kind, LessThan, Parameter, System, Value

# 회원 값 묶음 (ADR-0028). 매매법과 상관없이 여러 매매법의 수량 계산이 같이 쓴다.
ACCOUNT_SCOPE = "account"

# 계좌 크기는 선택 항목이다. 0이면 "넣지 않음"이고 수량 계산만 비운다 (알림은 그대로).
# 원화·달러를 따로 받는다. 하나로 받으면 서버가 환율과 그 시점을 정해야 한다 (사용자 결정 2026-11-20).
ACCOUNT_PARAMETERS = (
    Parameter("account_krw", "원화 계좌 크기", 0, minimum=0, maximum=10_000_000_000_000, kind=Kind.NUMBER, unit="원"),
    Parameter("account_usd", "달러 계좌 크기", 0, minimum=0, maximum=10_000_000_000, kind=Kind.NUMBER, unit="달러"),
    # 기본 1%: 스페란데오 1%, 엘더 2%, 에크하르트 단위당 1% (method-parameters.md)
    Parameter("risk_pct", "거래당 위험", 0.01, minimum=0.001, maximum=0.05, kind=Kind.RATIO),
)


@dataclass(frozen=True)
class Scope:
    """저장할 수 있는 설정 한 묶음. 매매법 하나이거나 회원 값(account)이다."""

    key: str
    name: str
    parameters: tuple[Parameter, ...]
    rules: tuple[LessThan, ...]
    conditions: tuple[Condition, ...]  # 알림 받을 조건. 회원 값에는 없다


def method_scope(system: System) -> Scope:
    return Scope(system.key, system.name, system.parameters, system.rules, system.conditions)


ACCOUNT = Scope(ACCOUNT_SCOPE, "계좌와 위험", ACCOUNT_PARAMETERS, (), ())


@dataclass(frozen=True)
class StoredSetting:
    """저장해 둔 한 묶음: 바꾼 값만(overrides)과 알림 받을 조건 키(alerts, 없으면 None = 모든 조건)."""

    overrides: dict[str, Value]
    alerts: list[str] | None
    updated_at: datetime


@dataclass(frozen=True)
class Problem:
    key: str  # 문제가 있는 수치 키 (관계 규칙이면 앞쪽 수치)
    message: str


def check_overrides(
    parameters: Sequence[Parameter], rules: Sequence[LessThan], overrides: Mapping[str, object]
) -> list[Problem]:
    declared = {item.key: item for item in parameters}
    problems: list[Problem] = []
    for key, value in overrides.items():
        item = declared.get(key)
        if item is None:
            problems.append(Problem(key, f"알 수 없는 수치입니다: {key}"))
            continue
        message = _check_one(item, value)
        if message is not None:
            problems.append(Problem(key, message))
    if problems:
        return problems  # 값 하나가 틀렸으면 관계는 보지 않는다 (틀린 값으로 비교하면 엉뚱한 문장이 나온다)
    final: dict[str, Value] = {item.key: item.default for item in parameters}
    final.update(overrides)  # type: ignore[arg-type]  위에서 종류를 확인했다
    for rule in rules:
        smaller, larger = final[rule.smaller], final[rule.larger]
        if not smaller < larger:  # type: ignore[operator]
            problems.append(
                Problem(
                    rule.smaller,
                    f"{declared[rule.smaller].name}({show_value(declared[rule.smaller], smaller)})은(는) "
                    f"{declared[rule.larger].name}({show_value(declared[rule.larger], larger)})보다 작아야 합니다.",
                )
            )
    return problems


def _check_one(item: Parameter, value: object) -> str | None:
    if item.kind == Kind.TOGGLE:
        return None if isinstance(value, bool) else f"{item.name}은(는) 켜기·끄기 값이어야 합니다."
    if item.kind == Kind.CHOICE:
        allowed = [stored for stored, _ in item.choices]
        if value in allowed:
            return None
        return f"{item.name}은(는) {', '.join(label for _, label in item.choices)} 중 하나여야 합니다."
    # 숫자들. JSON의 true/false는 파이썬에서 정수로 취급되므로 먼저 막는다.
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return f"{item.name}은(는) 숫자여야 합니다."
    if item.kind == Kind.INTEGER and not float(value).is_integer():
        return f"{item.name}은(는) 정수여야 합니다."
    low, high = item.minimum, item.maximum
    if (low is not None and value < low) or (high is not None and value > high):
        span = (
            f"{show_value(item, low) if low is not None else ''}~{show_value(item, high) if high is not None else ''}"
        )
        return f"{item.name}은(는) {span} 사이여야 합니다."
    return None


def show_value(item: Parameter, value: object) -> str:
    """화면에 보일 값. 비율은 %로, 선택지는 이름으로, 켜기·끄기는 켬·끔으로, 그 밖에는 단위를 붙인다."""
    if item.kind == Kind.TOGGLE and isinstance(value, bool):
        return "켬" if value else "끔"
    if item.kind == Kind.CHOICE:
        return next((label for stored, label in item.choices if stored == value), str(value))
    if item.kind == Kind.RATIO and isinstance(value, int | float):
        return f"{value * 100:g}%"
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return f"{value}{item.unit}"


def check_alerts(scope: Scope, alerts: Sequence[str] | None) -> list[Problem]:
    """알림 받을 조건은 그 매매법의 조건 키여야 한다. 회원 값에는 알림이 없다."""
    if alerts is None:
        return []
    if not scope.conditions:
        return [Problem("alerts", f"{scope.name}에는 알림 받을 조건이 없습니다.")]
    known = {item.key for item in scope.conditions}
    return [Problem("alerts", f"알 수 없는 조건입니다: {key}") for key in alerts if key not in known]


def only_changed(parameters: Sequence[Parameter], overrides: Mapping[str, Value]) -> dict[str, Value]:
    """기본값과 같은 값은 빼고 바꾼 값만 남긴다. 기본값을 고치면 안 바꾼 사람이 저절로 따라가게 (plan.md 8번)."""
    defaults = {item.key: item.default for item in parameters}
    return {key: value for key, value in overrides.items() if defaults.get(key) != value}
