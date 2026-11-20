"""내 수치 HTTP 엔드포인트 (plan.md 12번 4단계, ADR-0028).

- `GET /v1/methods`: 대표 매매법과 회원 값의 수치 선언. 로그인 없이 (둘러보기, ADR-0026).
- `GET·PUT /v1/me/settings/{scope}`: 내가 바꾼 수치. 로그인 필요.

저장이 거절되면 422와 함께 화면에 보일 문장을 준다. detail은 첫 문장(conventions 7번 오류 형식),
problems는 칸마다 문장 목록이라 화면이 그 칸 옆에 보여 줄 수 있다.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from signals.adapters.db.settings_repo import SqlAlchemySettingsRepository
from signals.api.v1.schemas import (
    ChoiceItem,
    ConditionItem,
    MethodsResponse,
    ParameterItem,
    RuleItem,
    ScopeItem,
    SettingRequest,
    SettingResponse,
)
from signals.domain.accounts.membership import Member
from signals.domain.checking.settings import Scope
from signals.services.settings_service import (
    SettingsRejected,
    SettingView,
    UnknownScope,
    list_scopes,
    read_setting,
    save_setting,
)


def _scope_item(scope: Scope) -> ScopeItem:
    return ScopeItem(
        key=scope.key,
        name=scope.name,
        parameters=[
            ParameterItem(
                key=item.key,
                name=item.name,
                kind=item.kind.value,
                unit=item.unit,
                default=item.default,
                minimum=item.minimum,
                maximum=item.maximum,
                choices=[ChoiceItem(value=value, label=label) for value, label in item.choices],
            )
            for item in scope.parameters
        ],
        rules=[RuleItem(smaller=rule.smaller, larger=rule.larger) for rule in scope.rules],
        conditions=[ConditionItem(key=item.key, side=item.side, name=item.name) for item in scope.conditions],
    )


def _setting(view: SettingView) -> SettingResponse:
    return SettingResponse(
        scope=view.scope.key,
        values=view.values,
        overrides=view.overrides,
        alerts=view.alerts,
        updated_at=view.updated_at,
    )


def settings_router(get_session, current_member) -> APIRouter:
    router = APIRouter()

    @router.get("/v1/methods", response_model=MethodsResponse)
    async def methods() -> MethodsResponse:
        return MethodsResponse(scopes=[_scope_item(scope) for scope in list_scopes()])

    @router.get("/v1/me/settings/{scope}", response_model=SettingResponse)
    async def read(
        scope: str, member: Member = Depends(current_member), session: AsyncSession = Depends(get_session)
    ) -> SettingResponse:
        try:
            view = await read_setting(SqlAlchemySettingsRepository(session), member.id, scope)
        except UnknownScope:
            raise HTTPException(status_code=404, detail=f"설정할 수 없는 매매법입니다: {scope}") from None
        return _setting(view)

    @router.put("/v1/me/settings/{scope}", response_model=SettingResponse)
    async def save(
        scope: str,
        body: SettingRequest,
        member: Member = Depends(current_member),
        session: AsyncSession = Depends(get_session),
    ):
        try:
            view = await save_setting(
                SqlAlchemySettingsRepository(session),
                member.id,
                scope,
                dict(body.overrides),
                body.alerts,
                datetime.now(UTC),
            )
        except UnknownScope:
            raise HTTPException(status_code=404, detail=f"설정할 수 없는 매매법입니다: {scope}") from None
        except SettingsRejected as error:
            return JSONResponse(
                status_code=422,
                content={
                    "detail": error.problems[0].message,
                    "problems": [{"key": p.key, "message": p.message} for p in error.problems],
                },
            )
        return _setting(view)

    return router
