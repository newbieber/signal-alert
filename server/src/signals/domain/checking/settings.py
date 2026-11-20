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

from signals.domain.checking.system import Kind, LessThan, Parameter, Value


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
                    f"{declared[rule.smaller].name}({_show(declared[rule.smaller], smaller)})은(는) "
                    f"{declared[rule.larger].name}({_show(declared[rule.larger], larger)})보다 작아야 합니다.",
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
        span = f"{_show(item, low) if low is not None else ''}~{_show(item, high) if high is not None else ''}"
        return f"{item.name}은(는) {span} 사이여야 합니다."
    return None


def _show(item: Parameter, value: object) -> str:
    """화면에 보일 값. 비율은 %로, 그 밖에는 단위를 붙인다."""
    if item.kind == Kind.RATIO and isinstance(value, int | float):
        return f"{value * 100:g}%"
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return f"{value}{item.unit}"
