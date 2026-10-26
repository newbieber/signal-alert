"""가입, 로그인, 열람, 정정, 처리정지, 탈퇴."""

import hashlib
import secrets
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from hujimoto.domain.accounts.membership import (
    ALREADY_JOINED,
    AUTH_REQUIRED,
    NOT_JOINED,
    POLICY_VERSION,
    AccessRecord,
    AccountExists,
    AccountNotFound,
    AuthRequired,
    Member,
    VerifiedIdentity,
    assert_can_login,
    assert_can_signup,
)
from hujimoto.repositories.account_repo import SqlAlchemyAccountRepository


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class AccountService:
    def __init__(self, repo: SqlAlchemyAccountRepository, session: AsyncSession) -> None:
        self._repo = repo
        self._session = session

    async def signup(
        self,
        identity: VerifiedIdentity,
        *,
        age_affirmed: bool,
        marketing_opt_in: bool,
        region: str,
        china_notice_accepted: bool,
    ) -> tuple[Member, str, tuple[AccessRecord, ...]]:
        assert_can_signup(
            provider=identity.provider,
            age_affirmed=age_affirmed,
            region=region,
            china_notice_accepted=china_notice_accepted,
        )
        if await self._repo.find(identity.provider, identity.subject) is not None:
            raise AccountExists(ALREADY_JOINED)
        now = utcnow()
        china = now if region == "CN" and china_notice_accepted else None
        member = Member(
            id=str(uuid4()),
            provider=identity.provider,
            subject=identity.subject,
            email=identity.email,
            marketing_opt_in=marketing_opt_in,
            processing_suspended=False,
            age_affirmed_at=now,
            china_notice_at=china,
            policy_version=POLICY_VERSION,
            created_at=now,
        )
        await self._repo.insert(member)
        await self._repo.add_log(member.id, "signup", now)
        token = secrets.token_urlsafe(32)
        await self._repo.save_session(member.id, token_hash(token), now)
        await self._commit_or_exists()
        return member, token, await self._repo.list_access(member.id)

    async def login(self, identity: VerifiedIdentity) -> tuple[Member, str, tuple[AccessRecord, ...]]:
        assert_can_login(provider=identity.provider)
        member = await self._repo.find(identity.provider, identity.subject)
        if member is None:
            raise AccountNotFound(NOT_JOINED)
        now = utcnow()
        if identity.email and identity.email != member.email:
            await self._repo.update_email(member.id, identity.email)
            member = Member(
                id=member.id,
                provider=member.provider,
                subject=member.subject,
                email=identity.email,
                marketing_opt_in=member.marketing_opt_in,
                processing_suspended=member.processing_suspended,
                age_affirmed_at=member.age_affirmed_at,
                china_notice_at=member.china_notice_at,
                policy_version=member.policy_version,
                created_at=member.created_at,
            )
            await self._repo.add_log(member.id, "correct", now)
        await self._repo.add_log(member.id, "login", now)
        token = secrets.token_urlsafe(32)
        await self._repo.save_session(member.id, token_hash(token), now)
        await self._session.commit()
        return member, token, await self._repo.list_access(member.id)

    async def authenticate(self, token: str) -> Member:
        member = await self._repo.member_by_token_hash(token_hash(token))
        if member is None:
            raise AuthRequired(AUTH_REQUIRED)
        return member

    async def record_view(self, member: Member) -> tuple[AccessRecord, ...]:
        await self._repo.add_log(member.id, "view", utcnow())
        await self._session.commit()
        return await self._repo.list_access(member.id)

    async def correct_marketing(self, member: Member, opt_in: bool) -> tuple[Member, tuple[AccessRecord, ...]]:
        now = utcnow()
        await self._repo.update_marketing(member.id, opt_in)
        await self._repo.add_log(member.id, "correct", now)
        await self._session.commit()
        updated = Member(
            id=member.id,
            provider=member.provider,
            subject=member.subject,
            email=member.email,
            marketing_opt_in=opt_in,
            processing_suspended=member.processing_suspended,
            age_affirmed_at=member.age_affirmed_at,
            china_notice_at=member.china_notice_at,
            policy_version=member.policy_version,
            created_at=member.created_at,
        )
        return updated, await self._repo.list_access(member.id)

    async def set_suspended(self, member: Member, suspended: bool) -> tuple[Member, tuple[AccessRecord, ...]]:
        now = utcnow()
        await self._repo.set_suspended(member.id, suspended)
        await self._repo.add_log(member.id, "suspend" if suspended else "resume", now)
        await self._session.commit()
        updated = Member(
            id=member.id,
            provider=member.provider,
            subject=member.subject,
            email=member.email,
            marketing_opt_in=member.marketing_opt_in,
            processing_suspended=suspended,
            age_affirmed_at=member.age_affirmed_at,
            china_notice_at=member.china_notice_at,
            policy_version=member.policy_version,
            created_at=member.created_at,
        )
        return updated, await self._repo.list_access(member.id)

    async def logout(self, token: str) -> None:
        await self._repo.delete_session(token_hash(token))
        await self._session.commit()

    async def withdraw(self, member: Member) -> None:
        await self._repo.erase(member.id, utcnow())
        await self._session.commit()

    async def _commit_or_exists(self) -> None:
        try:
            await self._session.commit()
        except IntegrityError:
            await self._session.rollback()
            raise AccountExists(ALREADY_JOINED) from None
