"""회원 HTTP 엔드포인트. 나이와 지역 확인이 끝난 뒤에만 구글에 인증 코드를 보낸다."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from sqlalchemy.ext.asyncio import AsyncSession

from signals.adapters.db.account_repo import SqlAlchemyAccountRepository
from signals.adapters.db.settings_repo import SqlAlchemySettingsRepository
from signals.api.v1.schemas import (
    AccessItem,
    LoginRequest,
    MarketingRequest,
    MemberResponse,
    SavedAlertItem,
    SavedSettingItem,
    SavedValueItem,
    SessionResponse,
    SignupRequest,
)
from signals.domain.accounts.membership import (
    AccessRecord,
    AccountError,
    AccountExists,
    AccountNotFound,
    AuthRequired,
    GoogleNotConfigured,
    Member,
    ProviderNotConnected,
    SignupRejected,
    assert_can_login,
    assert_can_signup,
    assert_redirect,
)
from signals.domain.accounts.policy import privacy_document
from signals.domain.accounts.terms import terms_document
from signals.services.account_service import AccountService
from signals.services.ports import IdentitySource
from signals.services.settings_service import SavedSetting, list_saved


def _setting_item(item: SavedSetting) -> SavedSettingItem:
    return SavedSettingItem(
        scope=item.scope,
        name=item.name,
        overrides=[SavedValueItem(key=v.key, name=v.name, value=v.value, text=v.text) for v in item.overrides],
        has_conditions=item.has_conditions,
        alerts=None if item.alerts is None else [SavedAlertItem(key=a.key, name=a.name) for a in item.alerts],
        updated_at=item.updated_at,
    )


async def _member_body(member: Member, access: tuple[AccessRecord, ...], session: AsyncSession) -> MemberResponse:
    """열람 내용. 회원 행, 접속기록, 저장한 설정(바꾼 값만)을 함께 보인다."""
    settings = await list_saved(SqlAlchemySettingsRepository(session), member.id)
    return MemberResponse(
        provider=member.provider,
        subject=member.subject,
        email=member.email,
        marketing_opt_in=member.marketing_opt_in,
        processing_suspended=member.processing_suspended,
        age_affirmed_at=member.age_affirmed_at,
        china_notice_at=member.china_notice_at,
        policy_version=member.policy_version,
        created_at=member.created_at,
        terms_version=member.terms_version,
        terms_agreed_at=member.terms_agreed_at,
        access=[AccessItem(action=item.action, at=item.at) for item in access],
        settings=[_setting_item(item) for item in settings],
    )


def _http(error: AccountError) -> HTTPException:
    if isinstance(error, AuthRequired):
        status = 401
    elif isinstance(error, AccountNotFound):
        status = 404
    elif isinstance(error, AccountExists):
        status = 409
    elif isinstance(error, GoogleNotConfigured):
        status = 503
    elif isinstance(error, (SignupRejected, ProviderNotConnected)):
        status = 400
    else:
        status = 400
    return HTTPException(status_code=status, detail=error.reason)


def _bearer(authorization: str | None) -> str:
    if authorization is None or not authorization.startswith("Bearer "):
        raise AuthRequired("로그인이 필요합니다.")
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise AuthRequired("로그인이 필요합니다.")
    return token


def account_router(get_session, source: IdentitySource, privacy_contact: str, support_contact: str = "") -> APIRouter:
    router = APIRouter()

    def service(session: AsyncSession) -> AccountService:
        return AccountService(SqlAlchemyAccountRepository(session))

    async def open_member(
        authorization: Annotated[str | None, Header()] = None,
        session: AsyncSession = Depends(get_session),
    ) -> tuple[Member, AccountService, str]:
        try:
            token = _bearer(authorization)
            current = service(session)
            member = await current.authenticate(token)
        except AccountError as error:
            raise _http(error) from error
        return member, current, token

    @router.get("/v1/privacy")
    def privacy() -> dict:
        return privacy_document(privacy_contact)

    @router.get("/v1/terms")
    def terms() -> dict:
        """이용약관 (ADR-0041). 가입 전에 읽으므로 로그인 없이 준다. 앱과 웹은 이 응답을 그대로 보인다."""
        return terms_document(support_contact)

    @router.post("/v1/accounts/signup", response_model=SessionResponse)
    async def signup(body: SignupRequest, session: AsyncSession = Depends(get_session)) -> SessionResponse:
        try:
            assert_can_signup(
                provider=body.provider,
                age_affirmed=body.age_affirmed,
                terms_agreed=body.terms_agreed,
                region=body.region,
                china_notice_accepted=body.china_notice_accepted,
            )
            assert_redirect(body.redirect_uri)
            identity = await source.exchange(body.credential, body.redirect_uri)
            member, token, access = await service(session).signup(
                identity,
                age_affirmed=body.age_affirmed,
                terms_agreed=body.terms_agreed,
                marketing_opt_in=body.marketing_opt_in,
                region=body.region,
                china_notice_accepted=body.china_notice_accepted,
            )
        except AccountError as error:
            raise _http(error) from error
        return SessionResponse(token=token, member=await _member_body(member, access, session))

    @router.post("/v1/accounts/login", response_model=SessionResponse)
    async def login(body: LoginRequest, session: AsyncSession = Depends(get_session)) -> SessionResponse:
        try:
            assert_can_login(provider=body.provider)
            assert_redirect(body.redirect_uri)
            identity = await source.exchange(body.credential, body.redirect_uri)
            member, token, access = await service(session).login(identity)
        except AccountError as error:
            raise _http(error) from error
        return SessionResponse(token=token, member=await _member_body(member, access, session))

    @router.get("/v1/accounts/me", response_model=MemberResponse)
    async def me(
        opened: tuple[Member, AccountService, str] = Depends(open_member),
        session: AsyncSession = Depends(get_session),
    ) -> MemberResponse:
        member, current, _token = opened
        try:
            access = await current.record_view(member)
        except AccountError as error:
            raise _http(error) from error
        return await _member_body(member, access, session)

    @router.patch("/v1/accounts/me", response_model=MemberResponse)
    async def correct(
        body: MarketingRequest,
        opened: tuple[Member, AccountService, str] = Depends(open_member),
        session: AsyncSession = Depends(get_session),
    ) -> MemberResponse:
        member, current, _token = opened
        try:
            updated, access = await current.correct_marketing(member, body.marketing_opt_in)
        except AccountError as error:
            raise _http(error) from error
        return await _member_body(updated, access, session)

    @router.post("/v1/accounts/me/suspension", response_model=MemberResponse)
    async def suspend(
        opened: tuple[Member, AccountService, str] = Depends(open_member),
        session: AsyncSession = Depends(get_session),
    ) -> MemberResponse:
        member, current, _token = opened
        try:
            updated, access = await current.set_suspended(member, True)
        except AccountError as error:
            raise _http(error) from error
        return await _member_body(updated, access, session)

    @router.delete("/v1/accounts/me/suspension", response_model=MemberResponse)
    async def resume(
        opened: tuple[Member, AccountService, str] = Depends(open_member),
        session: AsyncSession = Depends(get_session),
    ) -> MemberResponse:
        member, current, _token = opened
        try:
            updated, access = await current.set_suspended(member, False)
        except AccountError as error:
            raise _http(error) from error
        return await _member_body(updated, access, session)

    @router.delete("/v1/accounts/session", status_code=204)
    async def logout(opened: tuple[Member, AccountService, str] = Depends(open_member)) -> Response:
        _member, current, token = opened
        try:
            await current.logout(token)
        except AccountError as error:
            raise _http(error) from error
        return Response(status_code=204)

    @router.delete("/v1/accounts/me", status_code=204)
    async def withdraw(opened: tuple[Member, AccountService, str] = Depends(open_member)) -> Response:
        member, current, _token = opened
        try:
            await current.withdraw(member)
        except AccountError as error:
            raise _http(error) from error
        return Response(status_code=204)

    return router
