"""SQLAlchemy 테이블 정의. 도메인 모델과 분리해 둔다."""

from sqlalchemy import Boolean, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from signals.core.database import Base


class SymbolRow(Base):
    __tablename__ = "symbols"

    code: Mapped[str] = mapped_column(String(32), primary_key=True)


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


class SessionRow(Base):
    __tablename__ = "sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    member_id: Mapped[str] = mapped_column(String(36), index=True)
    created_at: Mapped[str] = mapped_column(String(40))


class AccessLogRow(Base):
    __tablename__ = "access_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[str] = mapped_column(String(36), index=True)
    action: Mapped[str] = mapped_column(String(32))
    at: Mapped[str] = mapped_column(String(40))
