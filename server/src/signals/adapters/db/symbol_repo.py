"""종목 테이블 저장소. 테이블이 비어 있으면 symbols.txt 내용을 한 번 넣는다."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from signals.adapters.db.tables import SymbolRow
from signals.core.database import make_session_factory
from signals.services.ports import SymbolRepositoryFactory


class SqlAlchemySymbolRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_codes(self) -> tuple[str, ...]:
        rows = await self._session.scalars(select(SymbolRow.code))
        return tuple(rows.all())


def symbol_repositories(session_factory: async_sessionmaker) -> SymbolRepositoryFactory:
    """services에 주입할 SymbolRepositoryFactory를 만든다. 열 때마다 새 세션을 만들고, 닫을 때 세션도 함께 닫는다."""

    @asynccontextmanager
    async def open_repository() -> AsyncIterator[SqlAlchemySymbolRepository]:
        async with session_factory() as session:
            yield SqlAlchemySymbolRepository(session)

    return open_repository


async def prepare_symbols(engine: AsyncEngine, symbols_file: Path) -> None:
    async with engine.begin() as connection:
        await connection.run_sync(SymbolRow.metadata.create_all)
    factory = make_session_factory(engine)
    async with factory() as session:
        count = await session.scalar(select(func.count()).select_from(SymbolRow))
        if count:
            return
        if not symbols_file.is_file():
            return
        for raw in symbols_file.read_text(encoding="utf-8").splitlines():
            code = raw.split("#", 1)[0].strip()
            if code:
                session.add(SymbolRow(code=code))
        await session.commit()
