"""종목 테이블. 비어 있으면 symbols.txt를 한 번 넣는다."""

from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from hujimoto.core.database import make_session_factory
from hujimoto.repositories.tables import SymbolRow


class SqlAlchemySymbolRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_codes(self) -> tuple[str, ...]:
        rows = await self._session.scalars(select(SymbolRow.code))
        return tuple(rows.all())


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
