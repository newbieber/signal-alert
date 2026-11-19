"""매일 검사 실행 기록(check_runs)과 보낼 알림(alerts outbox), 릴레이 (ADR-0019).

같은 시장·거래일 검사는 한 번만 진행하고, 같은 알림은 두 번 넣지 않으며, 알림은 커밋 뒤 릴레이가 큐에 넣는다.

진짜 동시 실행은 SQLite 테스트로 재현하기 어렵다. 여기서는 "먼저 잡은 쪽이 있으면 나중 쪽은 못 잡는다"를 순서대로 확인한다.
동시에 와도 하나만 잡는 건 DB가 보장한다(유일 제약, 조건부 UPDATE의 행 잠금).
"""

import asyncio
from datetime import UTC, date, timedelta

import pytest
from sqlalchemy import select

from signals.adapters.db.check_run_repo import SqlAlchemyAlertOutbox, SqlAlchemyCheckRuns
from signals.adapters.db.tables import AlertRow, CheckRunRow, StockRow, create_tables
from signals.core.database import make_engine, make_session_factory
from signals.domain.checking.alert import PendingAlert, decode_alert_message
from signals.domain.checking.alert_request import AlertRequest
from signals.domain.checking.check_run import FAILED, RUNNING, STALE_AFTER, SUCCEEDED
from signals.services.check_service import execute_daily_check
from signals.services.ports import QueueError
from signals.services.relay_service import relay_alerts
from tests.test_check_service import METHOD, NOW, FakeMarketData

DAY = date(2026, 10, 23)


def _with_runs(scenario):
    async def go():
        engine = make_engine("sqlite+aiosqlite:///:memory:")
        await create_tables(engine)
        session_factory = make_session_factory(engine)
        async with session_factory() as session:
            for symbol, market in (("SOXL", "US"), ("TQQQ", "US"), ("005930", "KR")):
                session.add(
                    StockRow(
                        symbol=symbol,
                        name=symbol,
                        market=market,
                        exchange="NYSE" if market == "US" else "KOSPI",
                        security_type="STOCK",
                        is_common_share=True,
                        isin_code="",
                        is_listed=True,
                        updated_at=NOW,
                    )
                )
            await session.commit()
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


async def _alerts(session_factory) -> list[tuple[str, str, bool]]:
    async with session_factory() as session:
        rows = await session.execute(
            select(StockRow.symbol, AlertRow.dedupe_key, AlertRow.published_at)
            .join(StockRow, StockRow.id == AlertRow.stock_id)
            .order_by(AlertRow.id)
        )
    return [(symbol, key, published is not None) for symbol, key, published in rows]


def _daily(source, *symbols, times: int = 1, clock=lambda: NOW, between=None):
    async def scenario(runs, session_factory):
        reports = []
        for index in range(times):
            if index and between is not None:
                between()
            reports.append(await execute_daily_check(Requests(*symbols), runs, source, clock=clock))
        return reports, await _rows(session_factory), await _alerts(session_factory)

    return _with_runs(scenario)


def test_daily_check_runs_once_per_market_and_session():
    source = FakeMarketData()
    reports, rows, _ = _daily(source, "SOXL", "005930", times=2)
    assert source.asked == ["SOXL", "005930"]  # 두 번째 실행은 시세를 받지 않는다
    assert "US 2026-10-23 검사는 이미 시작됐거나 끝났습니다. 건너뜁니다." in reports[1].lines
    assert rows == [("US", DAY, SUCCEEDED, True), ("KR", date(2026, 10, 26), SUCCEEDED, True)]
    assert reports[1].failed_markets == []


def test_market_with_no_quotes_is_failed_and_only_that_market_runs_again():
    source = FakeMarketData(failing={"SOXL"})
    reports, rows, _ = _daily(source, "SOXL", "005930", times=2)
    assert reports[0].failed_markets == ["US"]
    assert source.asked == ["SOXL", "005930", "SOXL"]  # US만 다시 돈다. KR은 이미 성공
    assert rows[1] == ("KR", date(2026, 10, 26), SUCCEEDED, True)


def test_newly_fired_alert_is_saved_not_sent():
    reports, rows, alerts = _daily(FakeMarketData(first_drop=True), "SOXL")
    assert reports[0].saved_alerts == 1
    assert rows == [("US", DAY, SUCCEEDED, True)]
    assert alerts == [("SOXL", "2026-09-15", False)]  # 아직 안 보냄 (published_at 비어 있음)


def test_rerun_after_partial_failure_does_not_save_the_same_alert_twice():
    """SOXL은 알림이 생겼고 TQQQ는 시세를 못 받았다 → failed. 다시 돌리면 TQQQ만 새로 생기고 SOXL은 중복 막기 키가 막는다."""
    failing = {"TQQQ"}
    source = FakeMarketData(failing=failing, first_drop=True)
    reports, rows, alerts = _daily(source, "SOXL", "TQQQ", times=2, between=failing.clear)
    assert reports[0].failed_markets == ["US"]
    assert (reports[0].saved_alerts, reports[1].saved_alerts) == (1, 1)
    assert rows == [("US", DAY, SUCCEEDED, True)]
    assert alerts == [("SOXL", "2026-09-15", False), ("TQQQ", "2026-09-15", False)]


def test_unexpected_error_marks_the_run_failed_and_is_raised():
    class Broken(FakeMarketData):
        async def fetch_daily(self, symbol, count=200):
            raise RuntimeError("버그")

    async def scenario(runs, session_factory):
        with pytest.raises(RuntimeError):
            await execute_daily_check(Requests("SOXL"), runs, Broken(), clock=lambda: NOW)
        return await _rows(session_factory)

    assert _with_runs(scenario) == [("US", DAY, FAILED, True)]


def test_no_requests_records_nothing():
    reports, rows, alerts = _daily(FakeMarketData())
    assert reports[0].lines == ["알림 요청이 없습니다."]
    assert rows == [] and alerts == []


def test_run_that_was_taken_over_saves_no_alerts():
    """느린 실행이 끝났을 때는 이미 다른 실행이 넘겨받았다. 알림도 상태도 저장하지 않는다(넘겨받은 쪽이 저장한다)."""
    alert = PendingAlert("SOXL", METHOD, "rsi_buy", "2026-10-23", "글")

    async def scenario(runs, session_factory):
        slow = await runs.claim("US", DAY, NOW, NOW - STALE_AFTER)
        late = NOW + STALE_AFTER + timedelta(minutes=1)
        await runs.claim("US", DAY, late, late - STALE_AFTER)
        saved = await runs.complete(slow, SUCCEEDED, [alert], late)
        return saved, await _rows(session_factory), await _alerts(session_factory)

    saved, rows, alerts = _with_runs(scenario)
    assert saved is None
    assert rows == [("US", DAY, RUNNING, False)]
    assert alerts == []


def test_check_run_times_are_utc():
    async def scenario(runs, session_factory):
        await runs.claim("US", DAY, NOW, NOW - STALE_AFTER)
        async with session_factory() as session:
            return (await session.execute(select(CheckRunRow.started_at))).scalar_one()

    assert _with_runs(scenario).tzinfo == UTC


class FakePublisher:
    """큐 대신 넣은 메시지를 모아 둔다. 소비자 테스트(test_consumer.py)가 이 메시지를 그대로 읽는다."""

    def __init__(self, failing: bool = False) -> None:
        self.messages: list[bytes] = []
        self._failing = failing

    async def publish(self, message: bytes) -> None:
        if self._failing:
            raise QueueError("브로커가 답하지 않음")
        self.messages.append(message)


def _relay_after_check(publisher, times: int = 1):
    async def scenario(runs, session_factory):
        await execute_daily_check(Requests("SOXL", "TQQQ"), runs, FakeMarketData(first_drop=True), clock=lambda: NOW)
        outbox = SqlAlchemyAlertOutbox(session_factory)
        reports = [await relay_alerts(outbox, publisher, clock=lambda: NOW, write=lambda _: None) for _ in range(times)]
        return reports, await _alerts(session_factory)

    return _with_runs(scenario)


def test_relay_publishes_unpublished_alerts_once():
    publisher = FakePublisher()
    reports, alerts = _relay_after_check(publisher, times=2)
    assert [report.published for report in reports] == [2, 0]  # 두 번째 릴레이는 넣을 게 없다
    assert [decode_alert_message(message) for message in publisher.messages] == [1, 2]  # 번호만 담는다
    assert alerts == [("SOXL", "2026-09-15", True), ("TQQQ", "2026-09-15", True)]


def test_relay_failure_leaves_the_alert_for_the_next_run():
    reports, alerts = _relay_after_check(FakePublisher(failing=True))
    assert reports[0].failed is True and reports[0].published == 0
    assert alerts == [("SOXL", "2026-09-15", False), ("TQQQ", "2026-09-15", False)]


def test_stock_whose_candles_were_not_collected_is_not_judged_and_fails_the_market():
    """수집이 실패해 DB 일봉이 어제까지뿐인 종목을 그대로 판정하면, 오늘 켜진 조건을 못 보고 succeeded로 끝난다."""
    source = FakeMarketData(first_drop=True)
    missing = {"TQQQ"}
    asked: list[tuple[list[str], object]] = []

    async def refresh(symbols, now):
        asked.append((symbols, now))
        return set(symbols) - missing

    async def scenario(runs, session_factory):
        first = await execute_daily_check(Requests("SOXL", "TQQQ"), runs, source, clock=lambda: NOW, refresh=refresh)
        missing.clear()
        second = await execute_daily_check(Requests("SOXL", "TQQQ"), runs, source, clock=lambda: NOW, refresh=refresh)
        return first, second, await _rows(session_factory), await _alerts(session_factory)

    first, second, rows, alerts = _with_runs(scenario)

    assert asked[0] == (["SOXL", "TQQQ"], NOW)
    assert "TQQQ 일봉 수집 실패, 판정하지 않음" in first.lines
    assert first.failed_markets == ["US"]
    assert source.asked == ["SOXL", "SOXL", "TQQQ"]  # 첫 실행에서 TQQQ는 읽지도 않는다
    assert second.failed_markets == []
    assert rows == [("US", DAY, SUCCEEDED, True)]
    assert alerts == [("SOXL", "2026-09-15", False), ("TQQQ", "2026-09-15", False)]
