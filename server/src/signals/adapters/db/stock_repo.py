"""종목 목록(stocks) 저장소. 거래소 목록을 받아 넣고 고치고, 목록에서 빠진 종목은 is_listed를 끈다.

같은 종목은 먼저 symbol로 찾고, 없으면 isin_code로 한 번 더 찾는다. 티커가 바뀐 종목(FB → META)을
새 행으로 넣지 않고 같은 행의 symbol만 고치려는 것이다. 그래야 이 행을 stock_id로 가리키는
알림 요청(나중에는 즐겨찾기도)을 고치지 않아도 된다 (ADR-0022).
"""

from collections import Counter, defaultdict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from signals.adapters.db.tables import StockRow
from signals.domain.stocks.listing import ListedStock, StoredStock
from signals.services.ports import StockRepositoryFactory


class SqlAlchemyStockRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def stock_by_symbol(self, symbol: str) -> StoredStock | None:
        row = await self._session.scalar(select(StockRow).where(StockRow.symbol == symbol))
        if row is None:
            return None
        return StoredStock(id=row.id, symbol=row.symbol, name=row.name, is_listed=row.is_listed)

    async def sync_exchange(self, exchange: str, stocks: list[ListedStock], at: datetime) -> tuple[int, int, int, int]:
        incoming = {stock.symbol: stock for stock in stocks}
        isins = [stock.isin_code for stock in stocks if stock.isin_code]
        # 거래소를 옮긴 종목(코스닥 → 코스피)과 티커가 바뀐 종목도 찾을 수 있게,
        # 이 거래소 행에 들어온 symbol 행과 들어온 isin_code 행을 함께 읽는다.
        query = select(StockRow).where(
            (StockRow.exchange == exchange) | StockRow.symbol.in_(list(incoming)) | StockRow.isin_code.in_(isins)
        )
        rows = list(await self._session.scalars(query))
        existing = {row.symbol: row for row in rows}
        renamable = _renamable_by_isin(rows, incoming)

        added = updated = renamed = delisted = 0
        for symbol, stock in incoming.items():
            row = existing.get(symbol)
            if row is None and (row := renamable.get(stock.isin_code)) is not None:
                del existing[row.symbol]
                row.symbol = symbol
                existing[symbol] = row
                _apply(row, stock, at)
                row.updated_at = at
                renamed += 1
                continue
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
        return added, updated, renamed, delisted

    async def commit(self) -> None:
        await self._session.commit()


def _renamable_by_isin(rows: list[StockRow], incoming: dict[str, ListedStock]) -> dict[str, StockRow]:
    """티커가 바뀐 것으로 볼 행을 isin_code별로 고른다.

    오늘 목록에 그 symbol이 없는 종목 하나가, 오늘 목록에 처음 보는 symbol 하나와 같은 isin_code일 때만 맞춘다.
    isin_code가 비었거나, 같은 isin_code가 여러 행·여러 종목이면 맞추지 않는다.
    잘못 합치면 다른 종목의 알림이 섞이므로, 애매하면 지금처럼 꺼진 행 + 새 행으로 갈라지는 쪽을 고른다.
    """
    known = {row.symbol for row in rows}
    new_isins = Counter(
        stock.isin_code for symbol, stock in incoming.items() if symbol not in known and stock.isin_code
    )
    gone: defaultdict[str, list[StockRow]] = defaultdict(list)
    for row in rows:
        if row.isin_code and row.symbol not in incoming:
            gone[row.isin_code].append(row)
    return {isin: found[0] for isin, found in gone.items() if len(found) == 1 and new_isins[isin] == 1}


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
