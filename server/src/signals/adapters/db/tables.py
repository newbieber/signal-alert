"""SQLAlchemy 테이블 정의. 도메인 모델과 분리해 둔다."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.orm import Mapped, mapped_column

from signals.adapters.db.schema import stamp_head
from signals.core.database import Base, UtcDateTime


class StockRow(Base):
    """종목 목록(종목 마스터). 상장 폐지된 종목도 지우지 않고 is_listed만 끈다 (ADR-0022).

    기본키는 대리키 id다. 미국 티커는 바뀔 수 있어서(FB → META) symbol을 기본키로 두면
    이 행을 가리키는 다른 테이블까지 고쳐야 한다. symbol은 유일 제약으로 중복만 막는다.
    """

    __tablename__ = "stocks"
    __table_args__ = (CheckConstraint("market in ('KR', 'US')", name="market"),)

    # SQLite는 INTEGER PRIMARY KEY만 자동 증가하므로 테스트 DB에서는 Integer로 만든다.
    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    market: Mapped[str] = mapped_column(String(2))
    exchange: Mapped[str] = mapped_column(String(16))
    security_type: Mapped[str] = mapped_column(String(32))
    is_common_share: Mapped[bool] = mapped_column(Boolean)
    isin_code: Mapped[str] = mapped_column(String(12))
    is_listed: Mapped[bool] = mapped_column(Boolean)
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)


class AlertRequestRow(Base):
    """알림 요청: 매일 검사할 종목과 매매법 (ADR-0022). 조건은 아직 고르지 않아 그 매매법의 모든 조건을 알린다.

    종목은 symbol이 아니라 stocks.id로 가리킨다. 티커가 바뀌어도(FB → META) 이 행을 고치지 않게 하려는 것이다.
    회원 칸은 아직 없다. 회원별 요청은 plan.md 12번 4~6단계에서 수치·즐겨찾기와 같이 정한다.
    """

    __tablename__ = "alert_requests"
    __table_args__ = (UniqueConstraint("stock_id", "method"),)

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    # 유일 제약 (stock_id, method)가 stock_id로 시작하므로 stock_id 인덱스를 따로 만들지 않는다 (conventions 12-1-1).
    stock_id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), ForeignKey("stocks.id"))
    method: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


async def create_tables(engine: AsyncEngine) -> None:
    """테스트 전용. 빈 SQLite 메모리 DB에 테이블을 바로 만든다.

    개발·운영 DB의 테이블은 Alembic 마이그레이션으로만 만들고 바꾼다 (`uv run alembic upgrade head`, conventions 12-4).
    create_all은 이미 있는 테이블의 구조를 바꾸지 않아서, 컬럼을 추가해도 DB에 반영되지 않는다.
    마이그레이션이 이 정의와 같은지는 tests/test_migrations.py가 확인한다.
    """
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    # 서버·CLI가 시작할 때 버전을 확인하므로(schema.py), 만든 DB를 head로 표시해 둔다.
    await stamp_head(engine)


class MemberRow(Base):
    __tablename__ = "members"
    __table_args__ = (UniqueConstraint("provider", "subject"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    provider: Mapped[str] = mapped_column(String(32))
    subject: Mapped[str] = mapped_column(String(255))
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    marketing_opt_in: Mapped[bool] = mapped_column(Boolean)
    processing_suspended: Mapped[bool] = mapped_column(Boolean)
    age_affirmed_at: Mapped[str] = mapped_column(String(40))
    china_notice_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    policy_version: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[str] = mapped_column(String(40))
    # 가입할 때 동의한 이용약관 (ADR-0041). 약관이 생기기 전에 가입한 회원은 비어 있다.
    terms_version: Mapped[str | None] = mapped_column(String(20))
    terms_agreed_at: Mapped[str | None] = mapped_column(String(40))


class MemberSettingRow(Base):
    """회원이 바꾼 수치 (plan.md 12번 4단계). 한 줄은 "이 회원의 이 범위(scope) 설정"이다.

    scope는 매매법 키(`fujimoto` 등)이거나 회원 값 묶음 `account`(원화·달러 계좌 크기, 거래당 위험 %)다.
    저장·확인·API를 한 벌로 쓰려고 같은 테이블에 둔다 (2026-11-20 결정).
    overrides는 **바꾼 값만** 담는다. 기본값은 코드의 선언이 들고 있어, 기본값을 고치면 안 바꾼 사람은 저절로 따라간다.
    alerts는 알림 받을 조건 키 목록이다(매매법 scope만). scope에 들어갈 수 있는 값은 코드에 선언된 것뿐이고 서비스가 확인한다.
    회원을 지울 때는 cascade에 맡기지 않고 erase()가 이 줄을 먼저 지운다 (conventions 12-2).
    """

    __tablename__ = "member_settings"

    member_id: Mapped[str] = mapped_column(String(36), ForeignKey("members.id"), primary_key=True)
    scope: Mapped[str] = mapped_column(String(32), primary_key=True)
    # 바꾼 값만. 이름이 values가 아닌 것은 MySQL 예약어(VALUES)를 피하려는 것이다.
    overrides: Mapped[dict] = mapped_column(JSON)
    alerts: Mapped[list | None] = mapped_column(JSON)  # 회원 값(account)에는 없다
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)


class SessionRow(Base):
    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    member_id: Mapped[str] = mapped_column(String(36), index=True)
    created_at: Mapped[str] = mapped_column(String(40))
    # 마지막으로 쓴 순간 (ADR-0039). 한 시간에 한 번만 고쳐 적는다. 비어 있으면 로그인한 뒤 아직 고쳐 적지 않은 것이다.
    last_used_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class AccessLogRow(Base):
    __tablename__ = "access_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[str] = mapped_column(String(36), index=True)
    action: Mapped[str] = mapped_column(String(32))
    at: Mapped[str] = mapped_column(String(40))


class CheckRunRow(Base):
    """매일 검사 실행 기록 (ADR-0019). 한 행은 "이 시장의 이 거래일 검사를 한 번 돌렸다"이다. 종목·회원별 행이 아니다.

    (market, session_date) 유일 제약으로 같은 날 검사가 두 번 시작되지 않게 한다. SELECT로 먼저 보지 않고 바로 INSERT하고,
    유일 제약 위반은 "이미 누가 시작함"으로 보고 정상 종료한다.
    실패한 날(failed)과 전원이 꺼져 running으로 남은 행(started_at이 오래됨)은 조건부 UPDATE 한 문장으로 넘겨받는다.
    """

    __tablename__ = "check_runs"
    __table_args__ = (
        UniqueConstraint("market", "session_date"),
        CheckConstraint("market in ('KR', 'US')", name="market"),
        CheckConstraint("status in ('running', 'succeeded', 'failed')", name="status"),
    )

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    market: Mapped[str] = mapped_column(String(2))
    session_date: Mapped[date] = mapped_column(Date)  # 그 시장 시간대 기준 거래일 (Candle.session_date와 같은 계산)
    status: Mapped[str] = mapped_column(String(16))
    started_at: Mapped[datetime] = mapped_column(UtcDateTime)
    finished_at: Mapped[datetime | None] = mapped_column(UtcDateTime)  # running이면 비어 있다


class AlertRow(Base):
    """보낼 알림 (outbox, ADR-0019). 검사는 알림을 보내지 않고 이 행을 넣는다.
    커밋 뒤 릴레이가 번호를 Kafka에 넣고(published_at), 소비자가 읽어 슬랙에 보낸다(sent_at).

    check_runs를 succeeded로 고치는 일과 같은 트랜잭션에 넣는다. 따로 커밋하면 그 사이에 죽었을 때
    "succeeded인데 알림 행이 없음"이 되어 알림이 조용히 사라진다.
    (stock_id, method, condition, dedupe_key) 유일 제약이 같은 알림을 두 번 넣지 못하게 한다 (ADR-0015 3번).
    일봉 매매법의 dedupe_key는 거래일(ISO)이다. 다시 돌린 검사가 같은 알림을 넣으려 하면 DB가 막는다.
    회원 칸(member_id)은 아직 없다. 회원별 검사(plan.md 12번 4~6단계) 때 마이그레이션으로 넣고 유일 제약 맨 앞에 더한다.
    """

    __tablename__ = "alerts"
    __table_args__ = (UniqueConstraint("stock_id", "method", "condition", "dedupe_key"),)

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    # 유일 제약이 stock_id로 시작하므로 stock_id 인덱스를 따로 만들지 않는다 (conventions 12-1-1).
    stock_id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), ForeignKey("stocks.id"))
    method: Mapped[str] = mapped_column(String(32))
    condition: Mapped[str] = mapped_column(String(32))
    dedupe_key: Mapped[str] = mapped_column(String(32))
    text: Mapped[str] = mapped_column(Text)  # 보낼 글. 켜진 그때의 지표 값이 들어 있어 "왜 왔지?"의 근거가 된다
    check_run_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), ForeignKey("check_runs.id"), index=True
    )
    fired_at: Mapped[datetime] = mapped_column(UtcDateTime)
    published_at: Mapped[datetime | None] = mapped_column(UtcDateTime, index=True)  # 비어 있으면 아직 큐에 안 넣음
    # 비어 있으면 아직 슬랙에 안 보냄. 소비자가 번호(PK)로 찾으므로 인덱스는 없다.
    # 같은 메시지를 두 번 읽어도 이 칸이 차 있으면 다시 보내지 않는다 (멱등 소비자).
    sent_at: Mapped[datetime | None] = mapped_column(UtcDateTime)


class DailyCandleRow(Base):
    """끝난 거래일의 일봉 (ADR-0023). 마감 전 봉은 넣지 않는다. 종가가 아직 바뀌기 때문이다.

    기본키는 자연키 (stock_id, session_date)다 (conventions 12-2). 같은 날을 다시 받으면 이 키로 덮어쓴다(upsert).
    종목은 symbol이 아니라 stocks.id로 가리킨다. 티커가 바뀌어도(FB → META) 일봉 행을 고치지 않는다.
    "이 종목의 이 기간"으로 찾으므로 기본키 순서가 그대로 인덱스가 된다 (conventions 12-1-1).
    가격은 Numeric으로 오차 없이 저장하고, 지표 계산은 도메인에서 float로 한다.
    """

    __tablename__ = "daily_candles"

    stock_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), ForeignKey("stocks.id"), primary_key=True
    )
    session_date: Mapped[date] = mapped_column(Date, primary_key=True)  # 그 시장 시간대 기준 거래일
    open: Mapped[Decimal] = mapped_column(Numeric(20, 6))
    high: Mapped[Decimal] = mapped_column(Numeric(20, 6))
    low: Mapped[Decimal] = mapped_column(Numeric(20, 6))
    close: Mapped[Decimal] = mapped_column(Numeric(20, 6))
    volume: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str] = mapped_column(String(3))
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime)  # 마지막으로 받아 덮어쓴 순간


class CandleBackfillRow(Base):
    """과거 봉 채우기(백필)가 끝난 기록 (ADR-0023). 행이 있으면 그 종목·봉 단위는 토스에 다시 묻지 않는다.

    진행 위치는 적지 않는다. 다시 돌리면 이미 저장된 가장 오래된 거래일부터 이어 받는다.
    끝났다는 사실만 따로 적는 이유: 상장한 지 5년이 안 된 종목은 "덜 받음"과 "다 받음"이 데이터로는 똑같이 생겼다.
    분봉 백필이 생기면 interval만 다르게 넣는다.
    """

    __tablename__ = "candle_backfills"
    # interval은 MySQL 예약어라 CHECK 문장에서는 백틱으로 감싼다(SQLite도 받는다). 컬럼 이름은 SQLAlchemy가 알아서 감싼다.
    __table_args__ = (CheckConstraint("`interval` in ('1d', '1m')", name="interval"),)

    stock_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), ForeignKey("stocks.id"), primary_key=True
    )
    interval: Mapped[str] = mapped_column(String(8), primary_key=True)
    completed_at: Mapped[datetime] = mapped_column(UtcDateTime)


class StockViewDayRow(Base):
    """종목 상세 조회 수, 종목·날짜(UTC)별 (ADR-0025). 검색 결과 순서에만 쓰고 화면에 띄우지 않는다.

    회원·기기 ID 없이 숫자만 둔다. 같은 사람의 반복은 Redis가 하루 한 번으로 걸러 센다.
    검색은 최근 30일 합으로 정렬한다. 누적이면 오래전 화제였던 종목이 계속 위에 남는다 (ADR-0005).
    배치(--flush-views, --once)가 Redis 숫자를 더하고, 30일보다 오래된 줄은 지운다.
    """

    __tablename__ = "stock_view_days"

    stock_id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), ForeignKey("stocks.id"), primary_key=True
    )
    view_date: Mapped[date] = mapped_column(Date, primary_key=True)  # 센 날 (UTC). 거래일이 아니다
    view_count: Mapped[int] = mapped_column(BigInteger)


class NoticeRow(Base):
    """공지 (ADR-0038). 운영자가 CLI로 넣고 뺀다. 회원과 묶이지 않는다.

    보이는 기간은 starts_at부터 ends_at 전까지다. ends_at이 비어 있으면 지울 때까지 보인다.
    """

    __tablename__ = "notices"

    id: Mapped[int] = mapped_column(BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(60))
    body: Mapped[str] = mapped_column(Text)
    starts_at: Mapped[datetime] = mapped_column(UtcDateTime)
    ends_at: Mapped[datetime | None] = mapped_column(UtcDateTime)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)
