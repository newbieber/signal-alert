"""마이그레이션 파일이 코드의 테이블 정의(Base.metadata)와 같은지 본다.

테스트는 빠르게 돌려고 create_all로 테이블을 만든다. 그래서 테이블을 바꾸고 마이그레이션을 빠뜨려도
다른 테스트는 통과한다. 이 테스트가 그 빈틈을 막는다.
"""

import asyncio

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect

import signals.adapters.db.tables  # noqa: F401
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
