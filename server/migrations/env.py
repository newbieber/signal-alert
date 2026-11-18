"""Alembic 실행 설정. DB 주소는 서버와 같은 곳(.env의 SIGNAL_DATABASE_URL)에서 읽는다.

alembic.ini에는 주소를 적지 않는다. 비밀번호가 git에 올라가고, .env와 값이 따로 놀기 때문이다.
테스트는 config.attributes["database_url"]로 주소를 넘긴다.
테이블 정의는 adapters/db/tables.py의 Base.metadata 하나다. autogenerate가 이것과 DB를 비교한다.
"""

import asyncio
import os
from logging.config import fileConfig

from alembic import context
from dotenv import load_dotenv
from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import create_async_engine

import signals.adapters.db.tables  # noqa: F401  테이블 클래스를 Base.metadata에 올린다
from signals.core.config import Settings, project_root, resolve_database_url
from signals.core.database import Base, UtcDateTime

config = context.config

if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def database_url() -> str:
    given = config.attributes.get("database_url")
    if given:
        return given
    # 서버 설정(Settings) 전체를 읽으면 슬랙·토스 키까지 있어야 한다. 마이그레이션에는 DB 주소만 있으면 되므로
    # 같은 환경 변수와 같은 기본값, 같은 경로 처리(resolve_database_url)만 쓴다.
    root = project_root()
    load_dotenv(root / ".env")
    url = os.environ.get("SIGNAL_DATABASE_URL", Settings.model_fields["database_url"].default)
    return resolve_database_url(url, root)


def render_item(type_: str, obj, autogen_context):
    """autogenerate가 커스텀 타입을 쓸 때 import도 같이 적게 한다. 안 그러면 마이그레이션 파일에서 NameError가 난다."""
    if type_ == "type" and isinstance(obj, UtcDateTime):
        autogen_context.imports.add("from signals.core.database import UtcDateTime")
        return "UtcDateTime()"
    return False  # 나머지는 Alembic 기본 방식


def configure(dialect: str, **kwargs) -> None:
    context.configure(
        target_metadata=target_metadata,
        # SQLite는 ALTER TABLE이 약해서, 컬럼을 바꿀 때 테이블을 새로 만들어 옮기는 batch 방식을 쓴다.
        render_as_batch=dialect == "sqlite",
        compare_type=True,
        render_item=render_item,
        **kwargs,
    )


def run_migrations_offline() -> None:
    """DB에 붙지 않고 SQL만 찍는다 (`alembic upgrade head --sql`)."""
    url = database_url()
    configure(url.split("+", 1)[0].split(":", 1)[0], url=url, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    configure(connection.dialect.name, connection=connection)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    engine = create_async_engine(database_url(), poolclass=pool.NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await engine.dispose()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        do_run_migrations(connection)
        return
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
