"""같은 저장소 테스트를 SQLite와 실제 MySQL 양쪽에 돌리기 위한 준비.

평소 `uv run pytest`는 SQLite 메모리 DB로만 돈다 (ADR-0017). DB마다 문장이 갈리는 코드(upsert 등)는
SQLite 줄만 지나가므로, `SIGNAL_TEST_MYSQL_URL`을 주면 같은 테스트를 Docker MySQL에도 돌린다.
주지 않으면 MySQL 쪽은 skipped로 보여서 "MySQL은 안 돌았다"가 결과에 남는다.

MySQL 쪽은 테스트마다 테이블을 전부 지우고 다시 만든다. 개발 DB(`signal`)를 지우지 않도록
DB 이름에 `test`가 없으면 거부한다. 테스트 DB 만들기는 server/README.md "MySQL로도 테스트".
"""

import os
from urllib.parse import urlparse

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from signals.adapters.db.tables import create_tables
from signals.core.database import Base, make_engine

MYSQL_URL_ENV = "SIGNAL_TEST_MYSQL_URL"
SQLITE_URL = "sqlite+aiosqlite:///:memory:"


def database_urls() -> list:
    """`@pytest.mark.parametrize("url", database_urls())`로 쓴다."""
    mysql_url = os.environ.get(MYSQL_URL_ENV)
    return [
        pytest.param(SQLITE_URL, id="sqlite"),
        pytest.param(
            mysql_url,
            id="mysql",
            marks=pytest.mark.skipif(not mysql_url, reason=f"{MYSQL_URL_ENV}가 없어 MySQL은 건너뜀"),
        ),
    ]


async def fresh_engine(url: str) -> AsyncEngine:
    """빈 테이블이 만들어진 엔진. MySQL이면 있던 테이블을 지우고 다시 만든다."""
    engine = make_engine(url)
    if engine.dialect.name == "mysql":
        name = urlparse(url).path.lstrip("/")
        if "test" not in name:
            await engine.dispose()
            raise RuntimeError(f"테스트가 테이블을 지우므로 이름에 test가 든 DB만 쓴다: {name}")
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.drop_all)
            # 마이그레이션 버전 표도 지운다. 남아 있으면 지운(또는 다른 브랜치의) 버전 번호 때문에 stamp가 실패한다.
            await connection.execute(text("DROP TABLE IF EXISTS alembic_version"))
    await create_tables(engine)
    return engine
