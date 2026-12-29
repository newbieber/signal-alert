"""사용 지표를 세는 저장소 (ADR-0037). 읽기만 하고, 건수 외에는 아무것도 꺼내지 않는다."""

from datetime import datetime

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from signals.adapters.db.account_repo import stamp
from signals.adapters.db.tables import (
    AccessLogRow,
    AlertRequestRow,
    AlertRow,
    CheckRunRow,
    MemberRow,
    MemberSettingRow,
    StockViewDayRow,
)
from signals.domain.checking.check_run import FAILED, SUCCEEDED
from signals.services.ports import UsageCounts


class SqlAlchemyUsageReader:
    """UsageReader 구현체."""

    def __init__(self, session_factory: async_sessionmaker) -> None:
        self._session_factory = session_factory

    async def count(self, since: datetime, until: datetime) -> UsageCounts:
        # 접속기록의 시각은 "2026-11-10T06:30:00Z" 모양의 글자라, 같은 모양으로 바꿔 글자끼리 견준다.
        log_since, log_until = stamp(since), stamp(until)

        def logged(action: str):
            return (
                select(func.count())
                .select_from(AccessLogRow)
                .where(AccessLogRow.action == action, AccessLogRow.at >= log_since, AccessLogRow.at < log_until)
            )

        def runs(status: str):
            return (
                select(func.count())
                .select_from(CheckRunRow)
                .where(CheckRunRow.status == status, CheckRunRow.started_at >= since, CheckRunRow.started_at < until)
            )

        fired = (AlertRow.fired_at >= since, AlertRow.fired_at < until)
        viewed = (StockViewDayRow.view_date >= since.date(), StockViewDayRow.view_date < until.date())
        async with self._session_factory() as session:

            async def one(query) -> int:
                return int(await session.scalar(query) or 0)

            return UsageCounts(
                members_total=await one(select(func.count()).select_from(MemberRow)),
                signups=await one(logged("signup")),
                logins=await one(logged("login")),
                settings_members_total=await one(select(func.count(distinct(MemberSettingRow.member_id)))),
                settings_saved=await one(
                    select(func.count())
                    .select_from(MemberSettingRow)
                    .where(MemberSettingRow.updated_at >= since, MemberSettingRow.updated_at < until)
                ),
                alert_stocks_total=await one(select(func.count(distinct(AlertRequestRow.stock_id)))),
                stock_views=await one(select(func.sum(StockViewDayRow.view_count)).where(*viewed)),
                stocks_viewed=await one(select(func.count(distinct(StockViewDayRow.stock_id))).where(*viewed)),
                alerts_fired=await one(select(func.count()).select_from(AlertRow).where(*fired)),
                alerts_sent=await one(
                    select(func.count()).select_from(AlertRow).where(*fired, AlertRow.sent_at.is_not(None))
                ),
                runs_succeeded=await one(runs(SUCCEEDED)),
                runs_failed=await one(runs(FAILED)),
            )
