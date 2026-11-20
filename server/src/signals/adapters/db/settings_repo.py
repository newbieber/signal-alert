"""회원 설정 저장소 (member_settings, ADR-0028). 한 줄은 회원 × 범위(매매법 또는 account)다."""

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from signals.adapters.db.tables import MemberSettingRow
from signals.domain.checking.settings import StoredSetting
from signals.domain.checking.system import Value


class SqlAlchemySettingsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, member_id: str, scope: str) -> StoredSetting | None:
        row = await self._session.get(MemberSettingRow, (member_id, scope))
        return None if row is None else _stored(row)

    async def list_for(self, member_id: str) -> list[tuple[str, StoredSetting]]:
        rows = await self._session.scalars(
            select(MemberSettingRow).where(MemberSettingRow.member_id == member_id).order_by(MemberSettingRow.scope)
        )
        return [(row.scope, _stored(row)) for row in rows]

    async def save(
        self, member_id: str, scope: str, overrides: dict[str, Value], alerts: list[str] | None, at: datetime
    ) -> None:
        # 기본키로 찾아 있으면 고치고 없으면 넣는다. 한 회원이 같은 범위를 동시에 두 번 저장하는 일은 드물어
        # SELECT 뒤 쓰기로 둔다. 겹치면 기본키가 하나를 막는다(나중 요청이 실패하고 다시 저장하면 된다).
        await self._session.merge(
            MemberSettingRow(member_id=member_id, scope=scope, overrides=overrides, alerts=alerts, updated_at=at)
        )

    async def commit(self) -> None:
        await self._session.commit()


def _stored(row: MemberSettingRow) -> StoredSetting:
    return StoredSetting(dict(row.overrides), list(row.alerts) if row.alerts is not None else None, row.updated_at)
