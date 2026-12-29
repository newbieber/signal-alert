"""사용 지표 (`signal --usage`, ADR-0037). 이미 있는 데이터를 세기만 한다."""

import asyncio
from datetime import UTC, date, datetime, timedelta

import pytest

from signals.adapters.db.account_repo import stamp
from signals.adapters.db.tables import (
    AccessLogRow,
    AlertRequestRow,
    AlertRow,
    CheckRunRow,
    MemberRow,
    MemberSettingRow,
    StockRow,
    StockViewDayRow,
)
from signals.adapters.db.usage_repo import SqlAlchemyUsageReader
from signals.core.database import make_session_factory
from signals.services.ports import UsageCounts
from signals.services.usage_service import usage_lines, usage_period, usage_report
from tests.databases import database_urls, fresh_engine

NOW = datetime(2026, 12, 29, 3, 0, tzinfo=UTC)
RECENT = NOW - timedelta(days=3)
OLD = NOW - timedelta(days=45)


def _member(member_id: str) -> MemberRow:
    return MemberRow(
        id=member_id,
        provider="google",
        subject=f"subject-{member_id}",
        email=f"{member_id}@example.invalid",
        marketing_opt_in=False,
        processing_suspended=False,
        age_affirmed_at=stamp(OLD),
        china_notice_at=None,
        policy_version="2026-11-20",
        created_at=stamp(OLD),
    )


def _stock(stock_id: int, symbol: str) -> StockRow:
    return StockRow(
        id=stock_id,
        symbol=symbol,
        name=symbol,
        market="KR",
        exchange="KOSPI",
        security_type="STOCK",
        is_common_share=True,
        isin_code=f"KR7{symbol}000",
        is_listed=True,
        updated_at=NOW,
    )


def _alert(stock_id: int, key: str, run_id: int, fired_at: datetime, sent: bool) -> AlertRow:
    return AlertRow(
        stock_id=stock_id,
        method="fujimoto",
        condition="rsi_low",
        dedupe_key=key,
        text="가상전자 · 후지모토 · RSI 30 이하 켜짐",
        check_run_id=run_id,
        fired_at=fired_at,
        published_at=fired_at if sent else None,
        sent_at=fired_at if sent else None,
    )


async def _seed(url: str):
    engine = await fresh_engine(url)
    factory = make_session_factory(engine)
    async with factory() as session:
        session.add_all([_stock(1, "900010"), _stock(2, "900020"), _stock(3, "900030")])
        session.add_all([_member("m1"), _member("m2"), _member("m3")])
        await session.flush()
        session.add_all(
            [
                AccessLogRow(member_id="m1", action="signup", at=stamp(RECENT)),
                AccessLogRow(member_id="m2", action="signup", at=stamp(OLD)),
                AccessLogRow(member_id="m1", action="login", at=stamp(RECENT)),
                AccessLogRow(member_id="m1", action="login", at=stamp(RECENT + timedelta(hours=1))),
                AccessLogRow(member_id="m2", action="login", at=stamp(OLD)),
                AccessLogRow(member_id="m1", action="view", at=stamp(RECENT)),
                MemberSettingRow(
                    member_id="m1", scope="fujimoto", overrides={"rsi_low": 28}, alerts=None, updated_at=RECENT
                ),
                MemberSettingRow(member_id="m1", scope="account", overrides={"risk": 1}, alerts=None, updated_at=OLD),
                MemberSettingRow(member_id="m2", scope="fujimoto", overrides={}, alerts=None, updated_at=OLD),
                AlertRequestRow(stock_id=1, method="fujimoto", created_at=OLD),
                AlertRequestRow(stock_id=2, method="fujimoto", created_at=OLD),
                StockViewDayRow(stock_id=1, view_date=RECENT.date(), view_count=5),
                StockViewDayRow(stock_id=2, view_date=RECENT.date(), view_count=2),
                StockViewDayRow(stock_id=1, view_date=OLD.date(), view_count=100),
            ]
        )
        runs = [
            CheckRunRow(
                market="KR", session_date=date(2026, 12, 24), status="succeeded", started_at=RECENT, finished_at=RECENT
            ),
            CheckRunRow(
                market="US", session_date=date(2026, 12, 24), status="failed", started_at=RECENT, finished_at=RECENT
            ),
            CheckRunRow(
                market="KR", session_date=date(2026, 11, 13), status="succeeded", started_at=OLD, finished_at=OLD
            ),
        ]
        session.add_all(runs)
        await session.flush()
        session.add_all(
            [
                _alert(1, "a", runs[0].id, RECENT, sent=True),
                _alert(2, "b", runs[0].id, RECENT, sent=False),
                _alert(1, "c", runs[2].id, OLD, sent=True),
            ]
        )
        await session.commit()
    return engine, factory


@pytest.mark.parametrize("url", database_urls())
def test_counts_only_what_happened_inside_the_period(url):
    async def run() -> UsageCounts:
        engine, factory = await _seed(url)
        try:
            return await SqlAlchemyUsageReader(factory).count(*usage_period(30, NOW))
        finally:
            await engine.dispose()

    assert asyncio.run(run()) == UsageCounts(
        members_total=3,
        signups=1,
        logins=2,
        settings_members_total=2,
        settings_saved=1,
        alert_stocks_total=2,
        stock_views=7,
        stocks_viewed=2,
        alerts_fired=2,
        alerts_sent=1,
        runs_succeeded=1,
        runs_failed=1,
    )


@pytest.mark.parametrize("url", database_urls())
def test_a_longer_period_reaches_older_rows_and_an_empty_database_is_all_zero(url):
    async def run() -> tuple[UsageCounts, UsageCounts]:
        engine, factory = await _seed(url)
        try:
            wide = await SqlAlchemyUsageReader(factory).count(*usage_period(60, NOW))
        finally:
            await engine.dispose()
        empty_engine = await fresh_engine(url)
        try:
            empty = await SqlAlchemyUsageReader(make_session_factory(empty_engine)).count(*usage_period(30, NOW))
        finally:
            await empty_engine.dispose()
        return wide, empty

    wide, empty = asyncio.run(run())
    assert (wide.signups, wide.logins, wide.stock_views, wide.alerts_fired, wide.runs_succeeded) == (2, 3, 107, 3, 2)
    assert empty == UsageCounts(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)


def test_report_never_prints_anything_that_identifies_a_member():
    async def run() -> list[str]:
        engine, factory = await _seed(database_urls()[0].values[0])
        try:
            return await usage_report(SqlAlchemyUsageReader(factory), 30, NOW)
        finally:
            await engine.dispose()

    text = "\n".join(asyncio.run(run()))
    assert "가입            1건 (지금 회원 3명)" in text
    for secret in ("m1", "m2", "example.invalid", "subject-"):
        assert secret not in text


def test_rates_show_a_dash_instead_of_dividing_by_zero():
    text = "\n".join(usage_lines(UsageCounts(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0), 7))
    assert "회원의 —" in text
    assert "성공률 —" in text


@pytest.mark.parametrize("days", [0, -1, 366])
def test_period_outside_one_day_to_a_year_is_rejected(days):
    with pytest.raises(ValueError, match="1일부터 365일"):
        usage_period(days, NOW)
