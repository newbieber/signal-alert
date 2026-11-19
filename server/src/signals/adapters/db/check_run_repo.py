"""매일 검사 실행 기록(check_runs)과 보낼 알림(alerts outbox) 저장소 (ADR-0019). 규칙은 domain/checking/check_run.py.

"먼저 SELECT로 보고 없으면 INSERT"는 쓰지 않는다. 두 프로세스가 동시에 SELECT하면 둘 다 "없음"을 보고 둘 다 시작한다.
- 처음 시작은 바로 INSERT하고, (market, session_date) 유일 제약 위반이면 "이미 있음"으로 본다.
- 넘겨받기는 조건까지 넣은 UPDATE 한 문장으로 하고, 고친 행 수가 1인 쪽만 맡는다.
- 끝낼 때는 알림 행 넣기와 상태 고치기를 한 트랜잭션에 한다. 따로 커밋하면 "succeeded인데 알림이 없음"이 생길 수 있다.
- 릴레이는 SELECT ... FOR UPDATE SKIP LOCKED로 행을 하나씩 잠가 큐에 넣는다. 릴레이가 둘이어도 같은 행을 같이 넣지 않는다.
- 소비자는 번호로 그 행을 SELECT ... FOR UPDATE로 잠그고(기다린다), sent_at이 비어 있을 때만 보낸다.
  같은 메시지를 두 소비자가 동시에 읽어도 뒤에 온 쪽은 앞쪽 커밋을 기다렸다가 sent_at이 찬 것을 본다.
"""

from collections.abc import Awaitable, Callable
from datetime import date, datetime

from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from signals.adapters.db.tables import AlertRow, CheckRunRow, StockRow
from signals.domain.checking.alert import Delivery, OutboxAlert, PendingAlert
from signals.domain.checking.check_run import FAILED, RUNNING, ClaimedRun


class SqlAlchemyCheckRuns:
    """CheckRunRepository 구현체. 부를 때마다 새 세션을 열고 바로 커밋한다. 다른 프로세스가 곧바로 봐야 하기 때문이다."""

    def __init__(self, session_factory: async_sessionmaker) -> None:
        self._session_factory = session_factory

    async def claim(self, market: str, session_date: date, now: datetime, stale_before: datetime) -> ClaimedRun | None:
        async with self._session_factory() as session:
            row = CheckRunRow(
                market=market, session_date=session_date, status=RUNNING, started_at=now, finished_at=None
            )
            session.add(row)
            try:
                await session.commit()
                return ClaimedRun(id=row.id, started_at=now)
            except IntegrityError:
                # 유일 제약 위반: 이 시장·거래일 행이 이미 있다. 장애가 아니라 예상한 결과다.
                await session.rollback()

            same_run = and_(CheckRunRow.market == market, CheckRunRow.session_date == session_date)
            retryable = or_(
                CheckRunRow.status == FAILED,
                and_(CheckRunRow.status == RUNNING, CheckRunRow.started_at < stale_before),
            )
            result = await session.execute(
                update(CheckRunRow).where(same_run, retryable).values(status=RUNNING, started_at=now, finished_at=None)
            )
            await session.commit()
            if result.rowcount != 1:
                return None  # 다른 실행이 돌고 있거나(최근 running), 이미 끝났거나(succeeded), 방금 누가 넘겨받았다
            run_id = (await session.execute(select(CheckRunRow.id).where(same_run))).scalar_one()
            return ClaimedRun(id=run_id, started_at=now)

    async def finish(self, run: ClaimedRun, status: str, now: datetime) -> bool:
        async with self._session_factory() as session:
            changed = await _set_status(session, run, status, now)
            await session.commit()
            return changed

    async def complete(self, run: ClaimedRun, status: str, alerts: list[PendingAlert], now: datetime) -> int | None:
        async with self._session_factory() as session:
            # 상태부터 고친다. 다른 실행이 넘겨받았으면 여기서 0행이 되고, 알림도 넣지 않고 되돌린다.
            if not await _set_status(session, run, status, now):
                await session.rollback()
                return None
            stock_ids = await _stock_ids(session, {alert.symbol for alert in alerts})
            saved = 0
            for alert in alerts:
                stock_id = stock_ids.get(alert.symbol)
                if stock_id is None:
                    continue  # 요청은 stocks를 가리키므로 생기지 않는다. 그사이 지워졌으면 넘긴다
                try:
                    # 한 행씩 세이브포인트 안에서 넣는다. 중복 막기 키에 걸린 행만 되돌리고 나머지는 그대로 둔다.
                    async with session.begin_nested():
                        session.add(
                            AlertRow(
                                stock_id=stock_id,
                                method=alert.method,
                                condition=alert.condition,
                                dedupe_key=alert.dedupe_key,
                                text=alert.text,
                                check_run_id=run.id,
                                fired_at=now,
                                published_at=None,
                            )
                        )
                    saved += 1
                except IntegrityError:
                    pass  # 같은 알림이 이미 있다 (다시 돌린 검사). 예상한 결과다
            await session.commit()
            return saved


async def _set_status(session: AsyncSession, run: ClaimedRun, status: str, now: datetime) -> bool:
    # started_at이 내가 적은 값과 같을 때만 고친다. 다르면 내 실행이 오래 걸려 다른 실행이 넘겨받은 것이다.
    result = await session.execute(
        update(CheckRunRow)
        .where(CheckRunRow.id == run.id, CheckRunRow.status == RUNNING, CheckRunRow.started_at == run.started_at)
        .values(status=status, finished_at=now)
    )
    return result.rowcount == 1


async def _stock_ids(session: AsyncSession, symbols: set[str]) -> dict[str, int]:
    if not symbols:
        return {}
    rows = await session.execute(select(StockRow.symbol, StockRow.id).where(StockRow.symbol.in_(symbols)))
    return {symbol: stock_id for symbol, stock_id in rows}


class SqlAlchemyAlertOutbox:
    """AlertOutbox·AlertDeliveries 구현체. 릴레이 쪽은 published_at, 소비자 쪽은 sent_at을 적는다."""

    def __init__(self, session_factory: async_sessionmaker) -> None:
        self._session_factory = session_factory

    async def publish_next(self, send: Callable[[OutboxAlert], Awaitable[None]], now: datetime) -> OutboxAlert | None:
        query = (
            select(AlertRow.id, StockRow.symbol, AlertRow.text)
            .join(StockRow, StockRow.id == AlertRow.stock_id)
            .where(AlertRow.published_at.is_(None))
            .order_by(AlertRow.id)
            .limit(1)
            # 다른 릴레이가 잠근 행은 기다리지 않고 건너뛴다 (MySQL 8). SQLite는 이 구문을 무시한다(한 번에 하나만 씀).
            .with_for_update(skip_locked=True, of=AlertRow)
        )
        async with self._session_factory() as session:
            row = (await session.execute(query)).first()
            if row is None:
                return None
            alert = OutboxAlert(id=row.id, symbol=row.symbol, text=row.text)
            await send(alert)  # 예외가 나면 세션이 닫히며 되돌린다. published_at은 빈 채로 남아 다음에 다시 보낸다
            await session.execute(update(AlertRow).where(AlertRow.id == alert.id).values(published_at=now))
            await session.commit()
            return alert

    async def deliver(self, alert_id: int, send: Callable[[OutboxAlert], Awaitable[None]], now: datetime) -> Delivery:
        query = (
            select(AlertRow.id, StockRow.symbol, AlertRow.text, AlertRow.sent_at)
            .join(StockRow, StockRow.id == AlertRow.stock_id)
            .where(AlertRow.id == alert_id)
            # 건너뛰지 않고 기다린다. 앞 소비자가 보내고 커밋하면 sent_at이 찬 행을 보게 된다.
            .with_for_update(of=AlertRow)
        )
        async with self._session_factory() as session:
            row = (await session.execute(query)).first()
            if row is None:
                return Delivery.MISSING
            if row.sent_at is not None:
                return Delivery.ALREADY_SENT
            await send(OutboxAlert(id=row.id, symbol=row.symbol, text=row.text))  # 예외면 되돌린다. sent_at은 빈 채로
            await session.execute(update(AlertRow).where(AlertRow.id == alert_id).values(sent_at=now))
            await session.commit()
            return Delivery.SENT
