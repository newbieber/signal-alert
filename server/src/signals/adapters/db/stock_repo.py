"""종목 목록(stocks) 저장소. 거래소 목록을 받아 넣고 고치고, 목록에서 빠진 종목은 is_listed를 끈다."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from signals.adapters.db.tables import StockRow
from signals.domain.stocks.listing import ListedStock
from signals.services.ports import StockRepositoryFactory


class SqlAlchemyStockRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def sync_exchange(self, exchange: str, stocks: list[ListedStock], at: datetime) -> tuple[int, int, int]:
        incoming = {stock.symbol: stock for stock in stocks}
        # 거래소를 옮긴 종목(코스닥 → 코스피)도 symbol로 찾아 고칠 수 있게, 이 거래소 행과 들어온 symbol 행을 함께 읽는다.
        query = select(StockRow).where((StockRow.exchange == exchange) | StockRow.symbol.in_(list(incoming)))
        existing = {row.symbol: row for row in await self._session.scalars(query)}

        added = updated = delisted = 0
        for symbol, stock in incoming.items():
            row = existing.get(symbol)
            if row is None:
                self._session.add(_new_row(stock, at))
                added += 1
                continue
            if _apply(row, stock, at):
                updated += 1
        for symbol, row in existing.items():
            if symbol not in incoming and row.exchange == exchange and row.is_listed:
                row.is_listed = False
                row.updated_at = at
                delisted += 1
        return added, updated, delisted

    async def commit(self) -> None:
        await self._session.commit()


def _new_row(stock: ListedStock, at: datetime) -> StockRow:
    return StockRow(
        symbol=stock.symbol,
        name=stock.name,
        market=stock.market,
        exchange=stock.exchange,
        security_type=stock.security_type,
        is_common_share=stock.is_common_share,
        isin_code=stock.isin_code,
        is_listed=True,
        updated_at=at,
    )


def _apply(row: StockRow, stock: ListedStock, at: datetime) -> bool:
    """바뀐 칸만 고친다. 하나라도 바뀌었으면 True."""
    wanted = {
        "name": stock.name,
        "market": stock.market,
        "exchange": stock.exchange,
        "security_type": stock.security_type,
        "is_common_share": stock.is_common_share,
        "isin_code": stock.isin_code,
        "is_listed": True,
    }
    changed = False
    for column, value in wanted.items():
        if getattr(row, column) != value:
            setattr(row, column, value)
            changed = True
    if changed:
        row.updated_at = at
    return changed


def stock_repositories(session_factory: async_sessionmaker) -> StockRepositoryFactory:
    """services에 주입할 StockRepositoryFactory를 만든다. 열 때마다 새 세션을 만들고, 닫을 때 세션도 함께 닫는다."""

    @asynccontextmanager
    async def open_repository() -> AsyncIterator[SqlAlchemyStockRepository]:
        async with session_factory() as session:
            yield SqlAlchemyStockRepository(session)

    return open_repository
