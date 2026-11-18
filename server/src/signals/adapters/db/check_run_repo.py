"""매일 검사 실행 기록(check_runs) 저장소 (ADR-0019). 규칙은 domain/checking/check_run.py.

"먼저 SELECT로 보고 없으면 INSERT"는 쓰지 않는다. 두 프로세스가 동시에 SELECT하면 둘 다 "없음"을 보고 둘 다 시작한다.
- 처음 시작은 바로 INSERT하고, (market, session_date) 유일 제약 위반이면 "이미 있음"으로 본다.
- 넘겨받기는 조건까지 넣은 UPDATE 한 문장으로 하고, 고친 행 수가 1인 쪽만 맡는다.
"""

from datetime import date, datetime

from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import async_sessionmaker

from signals.adapters.db.tables import CheckRunRow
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
            # started_at이 내가 적은 값과 같을 때만 고친다. 다르면 내 실행이 오래 걸려 다른 실행이 넘겨받은 것이다.
            result = await session.execute(
                update(CheckRunRow)
                .where(
                    CheckRunRow.id == run.id,
                    CheckRunRow.status == RUNNING,
                    CheckRunRow.started_at == run.started_at,
                )
                .values(status=status, finished_at=now)
            )
            await session.commit()
            return result.rowcount == 1
