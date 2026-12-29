"""공지(notices) 저장소 (ADR-0038)."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from signals.adapters.db.tables import NoticeRow
from signals.domain.support.notice import Notice
from signals.services.ports import NoticeRepositoryFactory


class SqlAlchemyNoticeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, title: str, body: str, starts_at: datetime, ends_at: datetime | None) -> int:
        row = NoticeRow(title=title, body=body, starts_at=starts_at, ends_at=ends_at, created_at=starts_at)
        self._session.add(row)
        await self._session.flush()
        return row.id

    async def remove(self, notice_id: int) -> bool:
        result = await self._session.execute(delete(NoticeRow).where(NoticeRow.id == notice_id))
        return result.rowcount > 0

    async def list_all(self) -> list[Notice]:
        rows = await self._session.scalars(select(NoticeRow).order_by(NoticeRow.starts_at.desc(), NoticeRow.id.desc()))
        return [
            Notice(id=row.id, title=row.title, body=row.body, starts_at=row.starts_at, ends_at=row.ends_at)
            for row in rows
        ]

    async def commit(self) -> None:
        await self._session.commit()


def notice_repositories(session_factory: async_sessionmaker) -> NoticeRepositoryFactory:
    """services에 주입할 NoticeRepositoryFactory를 만든다. 열 때마다 새 세션을 만들고, 닫을 때 함께 닫는다."""

    @asynccontextmanager
    async def open_repository() -> AsyncIterator[SqlAlchemyNoticeRepository]:
        async with session_factory() as session:
            yield SqlAlchemyNoticeRepository(session)

    return open_repository
