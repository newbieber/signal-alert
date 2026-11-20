"""내 수치 저장 (plan.md 12번 4단계, ADR-0028).

- 매매법 목록과 선언(`list_scopes`): 화면이 입력 칸을 그리는 데 쓴다. 판정 규칙이 있는 매매법과 회원 값(account).
- 읽기(`read_setting`): 기본값 위에 바꾼 값을 덮은 최종 수치, 바꾼 값, 알림 받을 조건.
- 저장(`save_setting`): domain/checking/settings.py로 확인하고, 기본값과 같은 값은 빼고 바꾼 값만 저장한다.
- 열람(`list_saved`): 저장한 그대로(바꾼 값, 알림 조건, 바꾼 시각)를 사람이 읽는 이름과 함께. 기본값은 회원의 정보가
  아니라서 넣지 않는다 (면접 노트 Q14). 이름은 선언에서 가져와 웹·앱이 따로 들고 있지 않게 한다.

화면이 막아도 서버가 다시 확인한다. API를 직접 부르는 요청은 화면을 거치지 않는다.
"""

from dataclasses import dataclass
from datetime import datetime

from signals.domain.checking.catalog import ready_systems
from signals.domain.checking.settings import (
    ACCOUNT,
    Problem,
    Scope,
    StoredSetting,
    check_alerts,
    check_overrides,
    method_scope,
    only_changed,
    show_value,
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


@dataclass(frozen=True)
class SavedValue:
    key: str
    name: str
    value: Value
    text: str  # 화면에 보일 값 (비율은 %, 단위, 선택지 이름)


@dataclass(frozen=True)
class SavedAlert:
    key: str
    name: str


@dataclass(frozen=True)
class SavedSetting:
    scope: str
    name: str
    overrides: list[SavedValue]
    has_conditions: bool  # 알림 받을 조건이 있는 범위인가 (회원 값 account는 없다)
    alerts: list[SavedAlert] | None  # None이면 모든 조건 (has_conditions가 거짓이면 늘 None)
    updated_at: datetime


async def list_saved(repository: SettingsRepository, member_id: str) -> list[SavedSetting]:
    """내 정보 열람에 보일 설정. 저장한 줄은 선언에서 사라졌어도 빼지 않는다 (들고 있는 것은 다 보여야 한다)."""
    order = {scope.key: index for index, scope in enumerate(list_scopes())}
    stored = sorted(await repository.list_for(member_id), key=lambda pair: (order.get(pair[0], len(order)), pair[0]))
    return [_saved(key, item) for key, item in stored]


def _saved(key: str, stored: StoredSetting) -> SavedSetting:
    try:
        scope: Scope | None = find_scope(key)
    except UnknownScope:
        scope = None
    parameters = {item.key: item for item in scope.parameters} if scope else {}
    conditions = {item.key: item.name for item in scope.conditions} if scope else {}
    overrides = []
    for name_key, value in stored.overrides.items():
        item = parameters.get(name_key)
        overrides.append(
            SavedValue(
                name_key, item.name if item else name_key, value, show_value(item, value) if item else str(value)
            )
        )
    alerts = None if stored.alerts is None else [SavedAlert(k, conditions.get(k, k)) for k in stored.alerts]
    has_conditions = bool(scope.conditions) if scope else stored.alerts is not None
    return SavedSetting(key, scope.name if scope else key, overrides, has_conditions, alerts, stored.updated_at)
