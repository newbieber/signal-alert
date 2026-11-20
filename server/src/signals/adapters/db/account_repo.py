"""회원, 세션, 접속기록 저장소. 세션에는 토큰 원문 대신 해시만 저장한다."""

from datetime import UTC, datetime

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from signals.adapters.db.tables import AccessLogRow, MemberRow, MemberSettingRow, SessionRow
from signals.core.clock import to_utc
from signals.domain.accounts.membership import AccessRecord, Member
from signals.services.ports import RepositoryConflict


def stamp(value: datetime) -> str:
    return to_utc(value).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_stamp(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def _member(row: MemberRow) -> Member:
    china = parse_stamp(row.china_notice_at) if row.china_notice_at else None
    return Member(
        id=row.id,
        provider=row.provider,
        subject=row.subject,
        email=row.email,
        marketing_opt_in=row.marketing_opt_in,
        processing_suspended=row.processing_suspended,
        age_affirmed_at=parse_stamp(row.age_affirmed_at),
        china_notice_at=china,
        policy_version=row.policy_version,
        created_at=parse_stamp(row.created_at),
    )


class SqlAlchemyAccountRepository:
    """AccountRepository 구현체. 트랜잭션 커밋·롤백도 여기서 처리하므로 서비스는 SQLAlchemy를 몰라도 된다."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def commit(self) -> None:
        try:
            await self._session.commit()
        except IntegrityError:
            await self._session.rollback()
            raise RepositoryConflict() from None

    async def rollback(self) -> None:
        await self._session.rollback()

    async def find(self, provider: str, subject: str) -> Member | None:
        row = await self._session.scalar(
            select(MemberRow).where(MemberRow.provider == provider, MemberRow.subject == subject)
        )
        if row is None:
            return None
        return _member(row)

    async def insert(self, member: Member) -> None:
        self._session.add(
            MemberRow(
                id=member.id,
                provider=member.provider,
                subject=member.subject,
                email=member.email,
                marketing_opt_in=member.marketing_opt_in,
                processing_suspended=member.processing_suspended,
                age_affirmed_at=stamp(member.age_affirmed_at),
                china_notice_at=stamp(member.china_notice_at) if member.china_notice_at else None,
                policy_version=member.policy_version,
                created_at=stamp(member.created_at),
            )
        )

    async def update_email(self, member_id: str, email: str | None) -> None:
        await self._session.execute(update(MemberRow).where(MemberRow.id == member_id).values(email=email))

    async def update_marketing(self, member_id: str, opt_in: bool) -> None:
        await self._session.execute(update(MemberRow).where(MemberRow.id == member_id).values(marketing_opt_in=opt_in))

    async def set_suspended(self, member_id: str, suspended: bool) -> None:
        await self._session.execute(
            update(MemberRow).where(MemberRow.id == member_id).values(processing_suspended=suspended)
        )

    async def add_log(self, member_id: str, action: str, at: datetime) -> None:
        self._session.add(AccessLogRow(member_id=member_id, action=action, at=stamp(at)))

    async def list_access(self, member_id: str) -> tuple[AccessRecord, ...]:
        rows = await self._session.scalars(
            select(AccessLogRow).where(AccessLogRow.member_id == member_id).order_by(AccessLogRow.id).limit(50)
        )
        return tuple(AccessRecord(action=row.action, at=parse_stamp(row.at)) for row in rows.all())

    async def save_session(self, member_id: str, token_hash: str, at: datetime) -> None:
        self._session.add(SessionRow(token_hash=token_hash, member_id=member_id, created_at=stamp(at)))

    async def member_by_token_hash(self, token_hash: str) -> Member | None:
        member_id = await self._session.scalar(select(SessionRow.member_id).where(SessionRow.token_hash == token_hash))
        if member_id is None:
            return None
        row = await self._session.scalar(select(MemberRow).where(MemberRow.id == member_id))
        if row is None:
            return None
        return _member(row)

    async def delete_session(self, token_hash: str) -> None:
        await self._session.execute(delete(SessionRow).where(SessionRow.token_hash == token_hash))

    async def session_hashes(self) -> tuple[str, ...]:
        rows = await self._session.scalars(select(SessionRow.token_hash))
        return tuple(rows.all())

    async def erase(self, member_id: str, at: datetime) -> None:
        await self._session.execute(
            update(AccessLogRow).where(AccessLogRow.member_id == member_id).values(member_id="")
        )
        # 회원을 가리키는 줄을 회원보다 먼저 지운다. member_settings는 members.id 외래키라 순서가 바뀌면 DB가 막는다.
        await self._session.execute(delete(MemberSettingRow).where(MemberSettingRow.member_id == member_id))
        await self._session.execute(update(MemberRow).where(MemberRow.id == member_id).values(subject="", email=None))
        await self._session.execute(delete(MemberRow).where(MemberRow.id == member_id))
        await self._session.execute(delete(SessionRow).where(SessionRow.member_id == member_id))
        self._session.add(AccessLogRow(member_id="", action="delete", at=stamp(at)))

    async def logs_for_member(self, member_id: str) -> int:
        rows = await self._session.scalars(select(AccessLogRow.id).where(AccessLogRow.member_id == member_id))
        return len(rows.all())
