"""SQLAlchemy 2.0 비동기 엔진. 테이블 정의는 repositories가 한다.

DB 컨벤션은 docs/conventions.md 12번, 고른 이유는 docs/adr/0011-db-conventions.md.
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime, MetaData
from sqlalchemy.engine import Dialect
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import TypeDecorator

from signals.core.clock import to_utc

# 제약·인덱스 이름을 규칙으로 만든다. 이름이 없으면 마이그레이션에서 그 제약을 지우거나 바꿀 수 없다.
NAMING_CONVENTION = {
    "pk": "pk_%(table_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class UtcDateTime(TypeDecorator[datetime]):
    """순간을 담는 컬럼 타입. 저장은 UTC, 읽으면 UTC 시간대가 붙은 datetime.

    SQLite·MySQL의 날짜 타입은 `DateTime(timezone=True)`를 줘도 시간대를 버린다.
    그래서 쓸 때 UTC로 바꾼 뒤 시간대를 떼어 저장하고, 읽을 때 UTC를 다시 붙인다.
    시간대가 없는 값을 쓰려 하면 NaiveDatetimeError가 난다.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return to_utc(value).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


def make_engine(url: str) -> AsyncEngine:
    kwargs: dict = {}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if url.endswith(":memory:") or url.endswith("sqlite+aiosqlite://"):
            kwargs["poolclass"] = StaticPool
    return create_async_engine(url, **kwargs)


def make_session_factory(engine: AsyncEngine) -> async_sessionmaker:
    return async_sessionmaker(engine, expire_on_commit=False)
