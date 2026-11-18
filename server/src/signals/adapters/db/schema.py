"""DB 구조 버전 확인 (fail fast). 서버와 CLI는 시작할 때 DB가 최신 마이그레이션(head)까지 적용됐는지 확인만 한다.

마이그레이션을 직접 돌리지는 않는다. 그건 배포의 한 단계(`uv run alembic upgrade head`)가 한 번만 한다.
서버 여러 대가 동시에 돌리면 같은 마이그레이션이 겹치고, 실패하면 반쯤 바뀐 DB 위에 서버가 뜨기 때문이다.
확인만 해 두면 "첫 요청 때 Table doesn't exist"가 "시작할 때 실패"로 앞당겨진다.
"""

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.ext.asyncio import AsyncEngine

from signals.core.config import project_root


class SchemaOutOfDate(Exception):
    """DB 구조 버전이 코드의 최신 마이그레이션과 다를 때 던진다. 메시지는 사람이 읽고 바로 할 일이다."""


def head_revision() -> str | None:
    """코드에 있는 최신 마이그레이션 번호. migrations/versions/가 기준이다."""
    config = Config(project_root() / "alembic.ini")
    return ScriptDirectory.from_config(config).get_current_head()


async def current_revision(engine: AsyncEngine) -> str | None:
    """DB에 적용된 마이그레이션 번호(alembic_version 테이블). 한 번도 적용하지 않았으면 None."""
    async with engine.connect() as connection:
        return await connection.run_sync(lambda sync: MigrationContext.configure(sync).get_current_revision())


async def ensure_schema_current(engine: AsyncEngine) -> None:
    head = head_revision()
    current = await current_revision(engine)
    if current != head:
        raise SchemaOutOfDate(
            f"DB 구조 버전이 {current or '없음'}인데 코드는 {head}입니다. 먼저 uv run alembic upgrade head 를 실행하세요."
        )


async def stamp_head(engine: AsyncEngine) -> None:
    """테스트 전용. create_all로 만든 DB를 head로 표시한다.

    tests/test_migrations.py가 head와 Base.metadata가 같은지 확인하므로, create_all 결과를 head로 봐도 된다.
    """
    script = ScriptDirectory.from_config(Config(project_root() / "alembic.ini"))
    async with engine.begin() as connection:
        await connection.run_sync(lambda sync: MigrationContext.configure(sync).stamp(script, "head"))
