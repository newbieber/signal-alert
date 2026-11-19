"""저장한 봉(daily_candles)과 백필 완료 기록(candle_backfills) 저장소 (ADR-0023).

덮어쓰기(upsert)는 SELECT로 먼저 보지 않고 SQL 한 문장으로 DB에 맡긴다. 먼저 보고 넣으면 두 실행이 같은 봉을 동시에 넣을 때
둘 다 "없음"을 보고 INSERT해서 나중 쪽이 기본키에 막혀 실패한다. 한 문장이면 DB가 하나씩 처리해 둘 다 성공한다.

upsert 문법은 DB마다 다르다(MySQL `ON DUPLICATE KEY UPDATE`, SQLite `ON CONFLICT DO UPDATE`). 갈리는 곳은 `_upsert` 하나다.
테스트는 SQLite로 돌지만 MySQL 문장도 같은 테스트로 확인한다 (`SIGNAL_TEST_MYSQL_URL`, tests/databases.py).
"""

from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from datetime import UTC, date, datetime, time
from decimal import Decimal

from sqlalchemy import Table, delete, func, select
from sqlalchemy.dialects import mysql, sqlite
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from signals.adapters.db.tables import CandleBackfillRow, DailyCandleRow, StockRow
from signals.domain.checking.market import NEW_YORK, SEOUL, Candle, market_of
from signals.domain.stocks.chart import DailyBar
from signals.domain.stocks.listing import StoredStock
from signals.services.ports import CandleRepositoryFactory, MarketDataError


class SqlAlchemyCandleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def save_daily(self, stock_id: int, market: str, candles: list[Candle], now: datetime) -> int:
        if not candles:
            return 0
        rows = [
            {
                "stock_id": stock_id,
                "session_date": candle.session_date(market),
                # 도메인은 float로 계산한다. repr 그대로 Decimal로 옮겨 이진 실수 오차(71600.0000000001)를 끌고 오지 않는다.
                "open": Decimal(str(candle.open)),
                "high": Decimal(str(candle.high)),
                "low": Decimal(str(candle.low)),
                "close": Decimal(str(candle.close)),
                "volume": candle.volume,
                "currency": candle.currency,
                "updated_at": now,
            }
            for candle in candles
        ]
        await _upsert(
            self._session,
            DailyCandleRow.__table__,
            rows,
            keys=("stock_id", "session_date"),
            update=("open", "high", "low", "close", "volume", "currency", "updated_at"),
        )
        return len(rows)

    async def oldest_session_date(self, stock_id: int) -> date | None:
        query = select(func.min(DailyCandleRow.session_date)).where(DailyCandleRow.stock_id == stock_id)
        return await self._session.scalar(query)

    async def daily_close(self, stock_id: int, session_date: date) -> Decimal | None:
        query = select(DailyCandleRow.close).where(
            DailyCandleRow.stock_id == stock_id, DailyCandleRow.session_date == session_date
        )
        return await self._session.scalar(query)

    async def drop_history_before(self, stock_id: int, session_date: date, interval: str) -> int:
        dropped = await self._session.execute(
            delete(DailyCandleRow).where(
                DailyCandleRow.stock_id == stock_id, DailyCandleRow.session_date < session_date
            )
        )
        await self._session.execute(
            delete(CandleBackfillRow).where(
                CandleBackfillRow.stock_id == stock_id, CandleBackfillRow.interval == interval
            )
        )
        return dropped.rowcount

    async def newest_session_date(self, stock_id: int) -> date | None:
        query = select(func.max(DailyCandleRow.session_date)).where(DailyCandleRow.stock_id == stock_id)
        return await self._session.scalar(query)

    async def is_backfilled(self, stock_id: int, interval: str) -> bool:
        query = select(CandleBackfillRow.stock_id).where(
            CandleBackfillRow.stock_id == stock_id, CandleBackfillRow.interval == interval
        )
        return await self._session.scalar(query) is not None

    async def daily_page(self, stock_id: int, before: date | None, limit: int) -> tuple[list[DailyBar], bool]:
        query = select(DailyCandleRow).where(DailyCandleRow.stock_id == stock_id)
        if before is not None:
            query = query.where(DailyCandleRow.session_date < before)
        # 하나 더 읽어 그보다 과거가 있는지 본다. 기본키 (stock_id, session_date) 순서 그대로 역순으로 읽는다.
        query = query.order_by(DailyCandleRow.session_date.desc()).limit(limit + 1)
        rows = list(await self._session.scalars(query))
        has_more = len(rows) > limit
        bars = [
            DailyBar(row.session_date, row.open, row.high, row.low, row.close, row.volume, row.currency)
            for row in reversed(rows[:limit])
        ]
        return bars, has_more

    async def unfinished_backfills(self, interval: str) -> list[StoredStock]:
        done = select(CandleBackfillRow.stock_id).where(CandleBackfillRow.interval == interval)
        query = (
            select(StockRow)
            .where(StockRow.id.in_(select(DailyCandleRow.stock_id).distinct()), StockRow.id.not_in(done))
            .order_by(StockRow.id)
        )
        rows = await self._session.scalars(query)
        return [StoredStock(id=row.id, symbol=row.symbol, name=row.name, is_listed=row.is_listed) for row in rows]

    async def mark_backfilled(self, stock_id: int, interval: str, now: datetime) -> None:
        await _upsert(
            self._session,
            CandleBackfillRow.__table__,
            [{"stock_id": stock_id, "interval": interval, "completed_at": now}],
            keys=("stock_id", "interval"),
            update=("completed_at",),
        )

    async def commit(self) -> None:
        await self._session.commit()


async def _upsert(
    session: AsyncSession, table: Table, rows: list[dict], keys: Sequence[str], update: Sequence[str]
) -> None:
    """있으면 update 칸을 고치고 없으면 넣는다. 문장 하나로 여러 행을 보낸다."""
    dialect = session.bind.dialect.name
    if dialect == "mysql":
        statement = mysql.insert(table).values(rows)
        # MySQL은 충돌한 키를 고르지 않는다. 기본키·유일 제약 어느 것에 걸려도 고친다. 이 테이블들은 기본키 하나뿐이다.
        statement = statement.on_duplicate_key_update({column: statement.inserted[column] for column in update})
    elif dialect == "sqlite":
        statement = sqlite.insert(table).values(rows)
        statement = statement.on_conflict_do_update(
            index_elements=list(keys), set_={column: statement.excluded[column] for column in update}
        )
    else:
        raise NotImplementedError(f"upsert를 만들지 않은 DB: {dialect}")
    await session.execute(statement)


class SqlAlchemyStoredDaily:
    """저장한 일봉을 읽어 Candle로 돌려준다 (DailyCandleReader). 매일 검사가 수집 뒤에 판정할 때 쓴다.

    거래일만 저장하므로 시각은 그 시장의 그날 0시로 되돌린다. 토스 일봉 시각이 이 모양이라
    Candle.session_date가 저장한 거래일과 같게 나온다.
    """

    def __init__(self, session_factory: async_sessionmaker) -> None:
        self._session_factory = session_factory

    async def fetch_daily(self, symbol: str, count: int = 200) -> list[Candle]:
        market = market_of(symbol)
        zone = SEOUL if market == "KR" else NEW_YORK
        query = (
            select(DailyCandleRow)
            .join(StockRow, StockRow.id == DailyCandleRow.stock_id)
            .where(StockRow.symbol == symbol)
            .order_by(DailyCandleRow.session_date.desc())
            .limit(count)
        )
        async with self._session_factory() as session:
            rows = list(await session.scalars(query))
        if not rows:
            raise MarketDataError(f"저장한 일봉이 없습니다: {symbol} (--backfill 또는 --collect 먼저)")
        return [
            Candle(
                timestamp=datetime.combine(row.session_date, time(), tzinfo=zone).astimezone(UTC),
                open=float(row.open),
                high=float(row.high),
                low=float(row.low),
                close=float(row.close),
                volume=row.volume,
                currency=row.currency,
            )
            for row in reversed(rows)
        ]


def candle_repositories(session_factory: async_sessionmaker) -> CandleRepositoryFactory:
    """services에 주입할 CandleRepositoryFactory. 열 때마다 새 세션을 만들고, 닫을 때 세션도 함께 닫는다."""

    @asynccontextmanager
    async def open_repository() -> AsyncIterator[SqlAlchemyCandleRepository]:
        async with session_factory() as session:
            yield SqlAlchemyCandleRepository(session)

    return open_repository
