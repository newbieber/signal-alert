"""공지를 넣고, 빼고, 지금 보일 것을 고른다 (ADR-0038). 넣고 빼는 일은 CLI가, 읽는 일은 API가 부른다."""

from datetime import datetime

from signals.domain.support.notice import ACTIVE_LIMIT, Notice, checked_notice
from signals.services.ports import NoticeRepositoryFactory


async def add_notice(
    repositories: NoticeRepositoryFactory, title: str, body: str, now: datetime, ends_at: datetime | None
) -> int:
    """지금부터 보이는 공지를 넣고 번호를 돌려준다. 제목·본문·기간이 틀리면 NoticeRejected."""
    title, body = checked_notice(title, body, now, ends_at)
    async with repositories() as repository:
        notice_id = await repository.add(title, body, now, ends_at)
        await repository.commit()
    return notice_id


async def remove_notice(repositories: NoticeRepositoryFactory, notice_id: int) -> bool:
    async with repositories() as repository:
        removed = await repository.remove(notice_id)
        await repository.commit()
    return removed


async def all_notices(repositories: NoticeRepositoryFactory) -> list[Notice]:
    async with repositories() as repository:
        return await repository.list_all()


async def active_notices(repositories: NoticeRepositoryFactory, now: datetime) -> list[Notice]:
    """지금 보이는 기간 안의 공지를 새 것부터, 많아도 ACTIVE_LIMIT개."""
    return [notice for notice in await all_notices(repositories) if notice.is_active(now)][:ACTIVE_LIMIT]
