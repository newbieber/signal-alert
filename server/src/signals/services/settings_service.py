"""내 수치 저장 (plan.md 12번 4단계, ADR-0028).

- 매매법 목록과 선언(`list_scopes`): 화면이 입력 칸을 그리는 데 쓴다. 판정 규칙이 있는 매매법과 회원 값(account).
- 읽기(`read_setting`): 기본값 위에 바꾼 값을 덮은 최종 수치, 바꾼 값, 알림 받을 조건.
- 저장(`save_setting`): domain/checking/settings.py로 확인하고, 기본값과 같은 값은 빼고 바꾼 값만 저장한다.

화면이 막아도 서버가 다시 확인한다. API를 직접 부르는 요청은 화면을 거치지 않는다.
"""

from dataclasses import dataclass
from datetime import datetime

from signals.domain.checking.catalog import ready_systems
from signals.domain.checking.settings import (
    ACCOUNT,
    Problem,
    Scope,
    check_alerts,
    check_overrides,
    method_scope,
    only_changed,
)
from signals.domain.checking.system import Value
from signals.services.ports import SettingsRepository


class UnknownScope(Exception):
    """저장할 수 없는 범위다(판정 규칙이 없는 매매법이거나 없는 이름)."""


class SettingsRejected(Exception):
    def __init__(self, problems: list[Problem]) -> None:
        super().__init__(problems[0].message)
        self.problems = problems


@dataclass(frozen=True)
class SettingView:
    scope: Scope
    values: dict[str, Value]  # 기본값 위에 바꾼 값을 덮은 최종 수치
    overrides: dict[str, Value]  # 바꾼 값만
    alerts: list[str] | None  # None이면 모든 조건 (회원 값은 늘 None)
    updated_at: datetime | None  # 한 번도 저장하지 않았으면 None


def list_scopes() -> list[Scope]:
    """판정 규칙이 있는 매매법(지금은 후지모토)과 회원 값. 규칙이 없는 매매법은 저장할 것이 없다."""
    return [method_scope(system) for system in ready_systems()] + [ACCOUNT]


def find_scope(key: str) -> Scope:
    for scope in list_scopes():
        if scope.key == key:
            return scope
    raise UnknownScope(key)


async def read_setting(repository: SettingsRepository, member_id: str, key: str) -> SettingView:
    scope = find_scope(key)
    stored = await repository.get(member_id, key)
    overrides = dict(stored.overrides) if stored else {}
    values = {item.key: item.default for item in scope.parameters} | overrides
    return SettingView(
        scope, values, overrides, stored.alerts if stored else None, stored.updated_at if stored else None
    )


async def save_setting(
    repository: SettingsRepository,
    member_id: str,
    key: str,
    overrides: dict[str, Value],
    alerts: list[str] | None,
    now: datetime,
) -> SettingView:
    scope = find_scope(key)
    problems = check_overrides(scope.parameters, scope.rules, overrides) + check_alerts(scope, alerts)
    if problems:
        raise SettingsRejected(problems)
    changed = only_changed(scope.parameters, overrides)
    await repository.save(member_id, key, changed, list(alerts) if alerts is not None else None, now)
    await repository.commit()
    return await read_setting(repository, member_id, key)
