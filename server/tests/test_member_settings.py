"""회원 설정(member_settings, 4단계). 회원 ID는 members.id 외래키이고, 탈퇴하면 erase()가 먼저 지운다.

SQLite와 MySQL 양쪽에 돈다. MySQL은 외래키를 지켜서, erase()가 설정보다 회원을 먼저 지우면 실패한다.
"""

import asyncio
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select

from signals.adapters.db.account_repo import SqlAlchemyAccountRepository
from signals.adapters.db.tables import MemberSettingRow
from signals.core.database import make_session_factory
from signals.domain.accounts.membership import Member
from tests.databases import database_urls, fresh_engine

NOW = datetime(2026, 11, 20, tzinfo=UTC)


def _member(member_id: str) -> Member:
    return Member(
        id=member_id,
        provider="google",
        subject=f"sub-{member_id}",
        email=None,
        marketing_opt_in=False,
        processing_suspended=False,
        age_affirmed_at=NOW,
        china_notice_at=None,
        policy_version="2026-10-22",
        created_at=NOW,
    )


@pytest.mark.parametrize("url", database_urls())
def test_withdrawal_erases_the_members_settings_first_and_leaves_others(url):
    async def go():
        engine = await fresh_engine(url)
        factory = make_session_factory(engine)
        async with factory() as session:
            repo = SqlAlchemyAccountRepository(session)
            for member_id in ("m-1", "m-2"):
                await repo.insert(_member(member_id))
            await session.commit()
            for member_id in ("m-1", "m-2"):
                session.add(
                    MemberSettingRow(
                        member_id=member_id,
                        scope="fujimoto",
                        overrides={"rsi_buy": 25},
                        alerts=["rsi_buy"],
                        updated_at=NOW,
                    )
                )
                session.add(
                    MemberSettingRow(
                        member_id=member_id,
                        scope="account",
                        overrides={"account_krw": 30000000},
                        alerts=None,
                        updated_at=NOW,
                    )
                )
            await session.commit()
        async with factory() as session:
            await SqlAlchemyAccountRepository(session).erase("m-1", NOW)
            await session.commit()
        async with factory() as session:
            left = (
                await session.execute(
                    select(MemberSettingRow.member_id, func.count()).group_by(MemberSettingRow.member_id)
                )
            ).all()
            row = await session.get(MemberSettingRow, ("m-2", "fujimoto"))
        await engine.dispose()
        return dict(left), row.overrides, row.alerts

    left, overrides, alerts = asyncio.run(go())

    assert left == {"m-2": 2}
    assert (overrides, alerts) == ({"rsi_buy": 25}, ["rsi_buy"])  # JSON이 모양 그대로 돌아온다
