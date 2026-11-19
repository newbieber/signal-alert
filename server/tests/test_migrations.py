"""마이그레이션 파일이 코드의 테이블 정의(Base.metadata)와 같은지 본다.

테스트는 빠르게 돌려고 create_all로 테이블을 만든다. 그래서 테이블을 바꾸고 마이그레이션을 빠뜨려도
다른 테스트는 통과한다. 이 테스트가 그 빈틈을 막는다.
"""

import asyncio

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect, text

import signals.adapters.db.tables  # noqa: F401
from signals.adapters.db.schema import SchemaOutOfDate, ensure_schema_current
from signals.adapters.db.tables import create_tables
from signals.core.config import project_root
from signals.core.database import Base, make_engine


def _config(url: str) -> Config:
    config = Config(project_root() / "alembic.ini")
    config.attributes["database_url"] = url
    config.attributes["configure_logger"] = False
    return config


async def _differences(url: str) -> list:
    engine = make_engine(url)
    async with engine.connect() as connection:
        found = await connection.run_sync(
            lambda sync: compare_metadata(MigrationContext.configure(sync), Base.metadata)
        )
    await engine.dispose()
    return found


async def _tables(url: str) -> set[str]:
    engine = make_engine(url)
    async with engine.connect() as connection:
        names = await connection.run_sync(lambda sync: set(inspect(sync).get_table_names()))
    await engine.dispose()
    return names


def test_upgrade_head_matches_table_definitions(tmp_path):
    url = "sqlite+aiosqlite:///" + (tmp_path / "migrate.db").as_posix()
    command.upgrade(_config(url), "head")
    assert asyncio.run(_differences(url)) == []


def test_downgrade_to_base_removes_every_table(tmp_path):
    url = "sqlite+aiosqlite:///" + (tmp_path / "migrate.db").as_posix()
    command.upgrade(_config(url), "head")
    command.downgrade(_config(url), "base")
    assert asyncio.run(_tables(url)) == {"alembic_version"}


async def _check(url: str) -> None:
    engine = make_engine(url)
    try:
        await ensure_schema_current(engine)
    finally:
        await engine.dispose()


def test_schema_check_passes_after_upgrade_head(tmp_path):
    url = "sqlite+aiosqlite:///" + (tmp_path / "migrate.db").as_posix()
    command.upgrade(_config(url), "head")
    asyncio.run(_check(url))


def test_schema_check_fails_on_a_database_without_migrations(tmp_path):
    url = "sqlite+aiosqlite:///" + (tmp_path / "empty.db").as_posix()
    with pytest.raises(SchemaOutOfDate, match="uv run alembic upgrade head"):
        asyncio.run(_check(url))


def test_schema_check_fails_when_database_is_behind(tmp_path):
    url = "sqlite+aiosqlite:///" + (tmp_path / "migrate.db").as_posix()
    command.upgrade(_config(url), "head")
    command.downgrade(_config(url), "base")
    with pytest.raises(SchemaOutOfDate, match="없음"):
        asyncio.run(_check(url))


def test_test_tables_are_marked_as_head():
    async def scenario():
        engine = make_engine("sqlite+aiosqlite:///:memory:")
        await create_tables(engine)
        try:
            await ensure_schema_current(engine)
        finally:
            await engine.dispose()

    asyncio.run(scenario())


async def _alert_times(url: str) -> list[tuple[bool, bool]]:
    engine = make_engine(url)
    async with engine.connect() as connection:
        rows = await connection.execute(text("SELECT published_at, sent_at FROM alerts ORDER BY id"))
        found = [(published is not None, sent is not None) for published, sent in rows]
    await engine.dispose()
    return found


async def _insert_alerts(url: str) -> None:
    """sent_at이 생기기 전의 alerts. 하나는 옛 릴레이가 슬랙에 바로 보냈고, 하나는 아직 안 보냈다."""
    engine = make_engine(url)
    async with engine.begin() as connection:
        for published_at in ("2026-11-18 22:10:00.000000", None):
            await connection.execute(
                text(
                    "INSERT INTO alerts (stock_id, method, condition, dedupe_key, text, check_run_id, fired_at, published_at)"
                    " VALUES (1, 'fujimoto', 'rsi_buy', :key, '글', 1, '2026-11-18 22:10:00.000000', :published_at)"
                ),
                {"key": published_at or "pending", "published_at": published_at},
            )
    await engine.dispose()


def test_sent_at_is_filled_for_alerts_the_old_relay_already_sent(tmp_path):
    url = "sqlite+aiosqlite:///" + (tmp_path / "migrate.db").as_posix()
    command.upgrade(_config(url), "e18d0453ba7c")  # alerts는 있고 sent_at은 없는 버전
    asyncio.run(_insert_alerts(url))
    command.upgrade(_config(url), "head")
    assert asyncio.run(_alert_times(url)) == [(True, True), (False, False)]
