"""요청마다 DB 세션을 열고, 로그인이 필요한 엔드포인트에 회원을 넣어 준다."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from signals.adapters.db.account_repo import SqlAlchemyAccountRepository
from signals.domain.accounts.membership import AUTH_REQUIRED, AccountError, Member
from signals.services.account_service import AccountService


def session_dependency(session_factory: async_sessionmaker):
    async def get_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    return get_session


def member_dependency(get_session):
    """로그인한 회원을 넣어 준다. 토큰이 없거나 맞지 않으면 401 (ADR-0026: 회원의 것은 로그인 필요)."""

    async def current_member(
        authorization: Annotated[str | None, Header()] = None,
        session: AsyncSession = Depends(get_session),
    ) -> Member:
        if authorization is None or not authorization.startswith("Bearer "):
            raise HTTPException(status_code=401, detail=AUTH_REQUIRED)
        token = authorization.removeprefix("Bearer ").strip()
        try:
            return await AccountService(SqlAlchemyAccountRepository(session)).authenticate(token)
        except AccountError as error:
            raise HTTPException(status_code=401, detail=error.reason) from error

    return current_member
