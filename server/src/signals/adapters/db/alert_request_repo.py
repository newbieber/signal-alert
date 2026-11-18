"""알림 요청(alert_requests) 저장소. 매일 검사가 읽고, CLI(--add-alert, --remove-alert)가 넣고 뺀다 (ADR-0022).

조건은 아직 저장하지 않으므로 요청마다 그 매매법의 모든 조건을 알린다(AlertRequest.conditions = None).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from signals.adapters.db.tables import AlertRequestRow, StockRow
from signals.domain.checking.alert_request import AlertRequest
from signals.domain.stocks.listing import StoredStock
from signals.services.ports import AlertRequestRepositoryFactory


class SqlAlchemyAlertRequests:
    """AlertRequestSource 구현체. 부를 때마다 새 세션으로 읽으므로 CLI로 고친 내용이 다음 검사에 반영된다."""

    def __init__(self, session_factory: async_sessionmaker) -> None:
        self._session_factory = session_factory

    async def list_requests(self) -> tuple[AlertRequest, ...]:
        # 상장 폐지된 종목도 그대로 돌려준다. 시세를 받지 못하면 검사 로그에 실패로 남아 눈에 띈다.
        query = (
            select(StockRow.symbol, AlertRequestRow.method)
            .join(StockRow, StockRow.id == AlertRequestRow.stock_id)
            .order_by(AlertRequestRow.id)
        )
        async with self._session_factory() as session:
            rows = (await session.execute(query)).all()
        return tuple(AlertRequest(symbol=symbol, method=method) for symbol, method in rows)


class SqlAlchemyAlertRequestRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def stock_by_symbol(self, symbol: str) -> StoredStock | None:
        row = await self._session.scalar(select(StockRow).where(StockRow.symbol == symbol))
        if row is None:
            return None
        return StoredStock(id=row.id, symbol=row.symbol, name=row.name, is_listed=row.is_listed)

    async def add(self, stock_id: int, method: str, at: datetime) -> bool:
        found = await self._session.scalar(
            select(AlertRequestRow.id).where(AlertRequestRow.stock_id == stock_id, AlertRequestRow.method == method)
        )
        if found is not None:
            return False
        self._session.add(AlertRequestRow(stock_id=stock_id, method=method, created_at=at))
        return True

    async def remove(self, stock_id: int) -> int:
        result = await self._session.execute(delete(AlertRequestRow).where(AlertRequestRow.stock_id == stock_id))
        return result.rowcount

    async def commit(self) -> None:
        await self._session.commit()


def alert_request_repositories(session_factory: async_sessionmaker) -> AlertRequestRepositoryFactory:
    """services에 주입할 AlertRequestRepositoryFactory를 만든다. 열 때마다 새 세션을 만들고, 닫을 때 함께 닫는다."""

    @asynccontextmanager
    async def open_repository() -> AsyncIterator[SqlAlchemyAlertRequestRepository]:
        async with session_factory() as session:
            yield SqlAlchemyAlertRequestRepository(session)

    return open_repository
