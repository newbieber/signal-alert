"""들어오는 시각은 모두 UTC로 바꿔 저장하고, 시간대가 없는 시각은 추측하지 않고 거부한다 (ADR-0012)."""

import asyncio
from datetime import UTC, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import Column, Integer, MetaData, Table, insert, select
from sqlalchemy.exc import StatementError

from signals.adapters.db.account_repo import stamp
from signals.adapters.market_data import toss
from signals.adapters.market_data.toss import TossError
from signals.core.clock import NaiveDatetimeError, to_utc
from signals.core.database import UtcDateTime, make_engine

SEOUL = ZoneInfo("Asia/Seoul")


def test_to_utc_converts_any_zone_to_the_same_instant_in_utc():
    seoul = datetime(2026, 11, 10, 16, 0, tzinfo=SEOUL)
    result = to_utc(seoul)
    assert result == datetime(2026, 11, 10, 7, 0, tzinfo=UTC)
    assert result.utcoffset() == timedelta(0)


def test_to_utc_rejects_naive_datetime():
    with pytest.raises(NaiveDatetimeError):
        to_utc(datetime(2026, 11, 10, 16, 0))  # noqa: DTZ001 - 거부하는지 확인하려고 일부러 시간대 없이 만든다


def test_account_stamp_writes_utc_and_rejects_naive():
    assert stamp(datetime(2026, 11, 10, 16, 0, tzinfo=SEOUL)) == "2026-11-10T07:00:00Z"
    with pytest.raises(NaiveDatetimeError):
        stamp(datetime(2026, 11, 10, 16, 0))  # noqa: DTZ001


def _table() -> Table:
    metadata = MetaData()
    return Table("events", metadata, Column("id", Integer, primary_key=True), Column("at", UtcDateTime))


def test_utc_datetime_column_stores_utc_and_reads_back_aware():
    table = _table()

    async def scenario():
        engine = make_engine("sqlite+aiosqlite://")
        async with engine.begin() as connection:
            await connection.run_sync(table.metadata.create_all)
            await connection.execute(insert(table).values(id=1, at=datetime(2026, 11, 10, 16, 0, tzinfo=SEOUL)))
            await connection.execute(
                insert(table).values(id=2, at=datetime(2026, 11, 9, 16, 0, tzinfo=timezone(timedelta(hours=-5))))
            )
            rows = (await connection.execute(select(table.c.at).order_by(table.c.id))).scalars().all()
        await engine.dispose()
        return rows

    first, second = asyncio.run(scenario())
    assert first == datetime(2026, 11, 10, 7, 0, tzinfo=UTC)
    assert first.tzinfo == UTC
    assert second == datetime(2026, 11, 9, 21, 0, tzinfo=UTC)


def test_utc_datetime_column_rejects_naive_datetime():
    table = _table()

    async def scenario():
        engine = make_engine("sqlite+aiosqlite://")
        try:
            async with engine.begin() as connection:
                await connection.run_sync(table.metadata.create_all)
                await connection.execute(insert(table).values(id=1, at=datetime(2026, 11, 10, 16, 0)))  # noqa: DTZ001
        finally:
            await engine.dispose()

    with pytest.raises(StatementError) as caught:
        asyncio.run(scenario())
    assert isinstance(caught.value.orig, NaiveDatetimeError)


def _payload(timestamp: str) -> dict:
    row = {
        "timestamp": timestamp,
        "openPrice": "197600",
        "highPrice": "203500",
        "lowPrice": "197600",
        "closePrice": "198300",
        "volume": "9512434",
        "currency": "KRW",
    }
    return {"result": {"candles": [row]}}


def test_toss_candle_time_is_stored_in_utc_but_keeps_the_korean_session_date():
    candle = toss.parse_candles(_payload("2026-11-10T00:00:00.000+09:00"))[0]
    assert candle.timestamp == datetime(2026, 11, 9, 15, 0, tzinfo=UTC)
    assert candle.timestamp.tzinfo == UTC
    assert candle.session_date("KR").isoformat() == "2026-11-10"


def test_toss_candle_without_timezone_is_rejected():
    with pytest.raises(TossError):
        toss.parse_candles(_payload("2026-11-10T00:00:00"))


def test_utc_datetime_column_keeps_microseconds_on_mysql():
    """MySQL의 DATETIME은 기본이 초 단위라서 UtcDateTime은 MySQL에서 DATETIME(6)으로 만든다."""
    from sqlalchemy.dialects import mysql, sqlite
    from sqlalchemy.schema import CreateTable

    table = Table("moments", MetaData(), Column("id", Integer, primary_key=True), Column("at", UtcDateTime))
    assert "DATETIME(6)" in str(CreateTable(table).compile(dialect=mysql.dialect()))
    assert "DATETIME(6)" not in str(CreateTable(table).compile(dialect=sqlite.dialect()))


def test_response_instants_are_sent_in_utc_and_naive_is_rejected():
    from pydantic import ValidationError

    from signals.api.v1.schemas import HealthResponse, LocalSchedule

    seoul = datetime(2026, 11, 11, 7, 10, tzinfo=ZoneInfo("Asia/Seoul"))
    body = HealthResponse(
        status="ok", symbols=[], run_at=LocalSchedule(local_time="07:10", time_zone="Asia/Seoul"), next_run=seoul
    ).model_dump(mode="json")
    assert body["next_run"] == "2026-11-10T22:10:00Z"
    with pytest.raises(ValidationError):
        HealthResponse(
            status="ok",
            symbols=[],
            run_at=LocalSchedule(local_time="07:10", time_zone="Asia/Seoul"),
            next_run=datetime(2026, 11, 11, 7, 10),  # noqa: DTZ001
        )
