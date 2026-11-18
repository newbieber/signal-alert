"""매일 검사 실행 기록(check_runs): 같은 시장·거래일 검사는 한 번만 진행한다 (ADR-0019).

진짜 동시 실행은 SQLite 테스트로 재현하기 어렵다. 여기서는 "먼저 잡은 쪽이 있으면 나중 쪽은 못 잡는다"를 순서대로 확인한다.
동시에 와도 하나만 잡는 건 DB가 보장한다(유일 제약, 조건부 UPDATE의 행 잠금).
"""

import asyncio
from datetime import UTC, date, timedelta

import pytest
from sqlalchemy import select

from signals.adapters.db.check_run_repo import SqlAlchemyCheckRuns
from signals.adapters.db.tables import CheckRunRow, create_tables
from signals.core.database import make_engine, make_session_factory
from signals.domain.checking.alert_request import AlertRequest
from signals.domain.checking.check_run import FAILED, RUNNING, STALE_AFTER, SUCCEEDED
from signals.services.check_service import execute_daily_check
from tests.test_check_service import METHOD, NOW, FakeMarketData, FakeNotifier

DAY = date(2026, 10, 23)


def _with_runs(scenario):
    async def go():
        engine = make_engine("sqlite+aiosqlite:///:memory:")
        await create_tables(engine)
        session_factory = make_session_factory(engine)
        try:
            return await scenario(SqlAlchemyCheckRuns(session_factory), session_factory)
        finally:
            await engine.dispose()

    return asyncio.run(go())


async def _rows(session_factory) -> list[tuple[str, date, str, bool]]:
    async with session_factory() as session:
        rows = (await session.execute(select(CheckRunRow).order_by(CheckRunRow.id))).scalars().all()
    return [(row.market, row.session_date, row.status, row.finished_at is not None) for row in rows]


def test_first_claim_wins_and_the_second_is_refused():
    async def scenario(runs, session_factory):
        first = await runs.claim("US", DAY, NOW, NOW - STALE_AFTER)
        second = await runs.claim("US", DAY, NOW, NOW - STALE_AFTER)
        return first, second, await _rows(session_factory)

    first, second, rows = _with_runs(scenario)
    assert first is not None
    assert second is None
    assert rows == [("US", DAY, RUNNING, False)]


def test_other_market_or_other_day_is_a_different_run():
    async def scenario(runs, _):
        us = await runs.claim("US", DAY, NOW, NOW - STALE_AFTER)
        kr = await runs.claim("KR", DAY, NOW, NOW - STALE_AFTER)
        next_day = await runs.claim("US", DAY + timedelta(days=1), NOW, NOW - STALE_AFTER)
        return us, kr, next_day

    assert all(run is not None for run in _with_runs(scenario))


def test_succeeded_run_is_not_run_again():
    async def scenario(runs, session_factory):
        run = await runs.claim("US", DAY, NOW, NOW - STALE_AFTER)
        await runs.finish(run, SUCCEEDED, NOW)
        later = NOW + timedelta(hours=5)
        return await runs.claim("US", DAY, later, later - STALE_AFTER), await _rows(session_factory)

    again, rows = _with_runs(scenario)
    assert again is None
    assert rows == [("US", DAY, SUCCEEDED, True)]


def test_failed_run_can_be_taken_over():
    async def scenario(runs, session_factory):
        run = await runs.claim("US", DAY, NOW, NOW - STALE_AFTER)
        await runs.finish(run, FAILED, NOW)
        later = NOW + timedelta(minutes=1)
        return await runs.claim("US", DAY, later, later - STALE_AFTER), await _rows(session_factory)

    again, rows = _with_runs(scenario)
    assert again is not None
    assert rows == [("US", DAY, RUNNING, False)]  # 행은 하나 그대로, 다시 running


def test_running_row_is_taken_over_only_when_it_is_stale():
    """전원이 꺼져 failed로 못 고친 실행. started_at이 STALE_AFTER보다 오래돼야 죽은 것으로 본다."""

    async def scenario(runs, _):
        await runs.claim("US", DAY, NOW, NOW - STALE_AFTER)
        soon = NOW + timedelta(minutes=5)
        late = NOW + STALE_AFTER + timedelta(minutes=1)
        return (
            await runs.claim("US", DAY, soon, soon - STALE_AFTER),
            await runs.claim("US", DAY, late, late - STALE_AFTER),
            await runs.claim("US", DAY, late, late - STALE_AFTER),  # 방금 넘겨받은 쪽이 있으니 못 잡는다
        )

    soon, late, again = _with_runs(scenario)
    assert soon is None
    assert late is not None
    assert again is None


def test_slow_run_does_not_overwrite_the_run_that_took_over():
    async def scenario(runs, session_factory):
        slow = await runs.claim("US", DAY, NOW, NOW - STALE_AFTER)
        late = NOW + STALE_AFTER + timedelta(minutes=1)
        taker = await runs.claim("US", DAY, late, late - STALE_AFTER)
        slow_finished = await runs.finish(slow, SUCCEEDED, late)
        taker_finished = await runs.finish(taker, SUCCEEDED, late)
        return slow_finished, taker_finished, await _rows(session_factory)

    slow_finished, taker_finished, rows = _with_runs(scenario)
    assert slow_finished is False
    assert taker_finished is True
    assert rows == [("US", DAY, SUCCEEDED, True)]


class Requests:
    def __init__(self, *symbols: str) -> None:
        self._requests = tuple(AlertRequest(symbol, METHOD) for symbol in symbols)

    async def list_requests(self):
        return self._requests


def _daily(source, *symbols, times: int = 1, clock=lambda: NOW):
    async def scenario(runs, session_factory):
        reports = [
            await execute_daily_check(Requests(*symbols), runs, source, FakeNotifier(), clock=clock)
            for _ in range(times)
        ]
        return reports, await _rows(session_factory)

    return _with_runs(scenario)


def test_daily_check_runs_once_per_market_and_session():
    source = FakeMarketData()
    reports, rows = _daily(source, "SOXL", "005930", times=2)
    assert source.asked == ["SOXL", "005930"]  # 두 번째 실행은 시세를 받지 않는다
    assert "US 2026-10-23 검사는 이미 시작됐거나 끝났습니다. 건너뜁니다." in reports[1].lines
    assert rows == [("US", DAY, SUCCEEDED, True), ("KR", date(2026, 10, 26), SUCCEEDED, True)]
    assert reports[1].failed_markets == []


def test_market_with_no_quotes_at_all_is_failed_and_can_be_run_again():
    source = FakeMarketData(failing={"SOXL"})
    reports, rows = _daily(source, "SOXL", "005930", times=2)
    assert reports[0].failed_markets == ["US"]
    assert source.asked == ["SOXL", "005930", "SOXL"]  # US만 다시 돈다. KR은 이미 성공
    assert rows[1] == ("KR", date(2026, 10, 26), SUCCEEDED, True)


def test_some_quotes_missing_is_still_succeeded():
    """일부 종목만 실패하면 성공으로 둔다. 다시 돌리면 다른 종목 알림이 두 번 가기 때문이다."""
    source = FakeMarketData(failing={"SOXL"})
    reports, rows = _daily(source, "SOXL", "TQQQ")
    assert reports[0].failed_markets == []
    assert rows == [("US", DAY, SUCCEEDED, True)]


def test_unexpected_error_marks_the_run_failed_and_is_raised():
    class Broken(FakeMarketData):
        async def fetch_daily(self, symbol, count=200):
            raise RuntimeError("버그")

    async def scenario(runs, session_factory):
        with pytest.raises(RuntimeError):
            await execute_daily_check(Requests("SOXL"), runs, Broken(), FakeNotifier(), clock=lambda: NOW)
        return await _rows(session_factory)

    assert _with_runs(scenario) == [("US", DAY, FAILED, True)]


def test_no_requests_records_nothing():
    reports, rows = _daily(FakeMarketData())
    assert reports[0].lines == ["알림 요청이 없습니다."]
    assert rows == []


def test_check_run_times_are_utc():
    async def scenario(runs, session_factory):
        await runs.claim("US", DAY, NOW, NOW - STALE_AFTER)
        async with session_factory() as session:
            return (await session.execute(select(CheckRunRow.started_at))).scalar_one()

    assert _with_runs(scenario).tzinfo == UTC
