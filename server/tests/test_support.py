"""공지, 자주 묻는 질문, 문의 (ADR-0038)."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from signals.adapters.db.notice_repo import notice_repositories
from signals.api.app import create_app
from signals.cli import parse_until
from signals.core.database import make_engine, make_session_factory
from signals.domain.support.faq import FAQS
from signals.domain.support.notice import ACTIVE_LIMIT, BODY_MAX, TITLE_MAX, Notice, NoticeRejected, checked_notice
from signals.services.support_service import active_notices, add_notice, all_notices, remove_notice
from tests.databases import database_urls, fresh_engine
from tests.test_http import _settings

NOW = datetime(2026, 12, 29, 3, 0, tzinfo=UTC)


def test_notice_is_shown_from_start_until_just_before_end():
    notice = Notice(1, "점검", "내용", NOW, NOW + timedelta(hours=2))
    assert not notice.is_active(NOW - timedelta(seconds=1))
    assert notice.is_active(NOW)
    assert notice.is_active(NOW + timedelta(hours=2) - timedelta(seconds=1))
    assert not notice.is_active(NOW + timedelta(hours=2))


def test_notice_without_an_end_stays_until_removed():
    assert Notice(1, "안내", "내용", NOW, None).is_active(NOW + timedelta(days=3650))


def test_checked_notice_trims_and_keeps_text_within_limits():
    assert checked_notice("  점검 안내 ", " 내용 ", NOW, None) == ("점검 안내", "내용")
    assert checked_notice("가" * TITLE_MAX, "나" * BODY_MAX, NOW, None)[0] == "가" * TITLE_MAX


@pytest.mark.parametrize(
    ("title", "body", "ends_at", "reason"),
    [
        ("  ", "내용", None, "제목이 비어"),
        ("가" * (TITLE_MAX + 1), "내용", None, "제목은"),
        ("제목", "", None, "본문이 비어"),
        ("제목", "나" * (BODY_MAX + 1), None, "본문은"),
        ("제목", "내용", NOW, "이미 지났습니다"),
        ("제목", "내용", NOW - timedelta(days=1), "이미 지났습니다"),
    ],
)
def test_checked_notice_rejects_with_a_reason(title, body, ends_at, reason):
    with pytest.raises(NoticeRejected, match=reason):
        checked_notice(title, body, NOW, ends_at)


def test_until_means_the_end_of_that_day_in_korea():
    assert parse_until(None) is None
    # 한국 12월 31일 끝 = 1월 1일 0시(한국) = 12월 31일 15시(UTC)
    assert parse_until("2026-12-31") == datetime(2026, 12, 31, 15, 0, tzinfo=UTC)
    with pytest.raises(NoticeRejected, match="2026-12-31 모양"):
        parse_until("내일")


@pytest.mark.parametrize("url", database_urls())
def test_added_notices_come_back_newest_first_and_ended_or_removed_ones_drop_out(url):
    async def scenario():
        engine = await fresh_engine(url)
        repositories = notice_repositories(make_session_factory(engine))
        try:
            first = await add_notice(repositories, "첫 공지", "내용", NOW, None)
            second = await add_notice(
                repositories, "점검 안내", "두 시간", NOW + timedelta(hours=1), NOW + timedelta(hours=3)
            )
            third = await add_notice(repositories, "지울 공지", "내용", NOW + timedelta(hours=2), None)
            everything = [n.id for n in await all_notices(repositories)]
            during = [n.title for n in await active_notices(repositories, NOW + timedelta(hours=2))]
            assert await remove_notice(repositories, third)
            assert not await remove_notice(repositories, third)
            after = [n.title for n in await active_notices(repositories, NOW + timedelta(hours=4))]
            return everything, [third, second, first], during, after
        finally:
            await engine.dispose()

    everything, expected, during, after = asyncio.run(scenario())
    assert everything == expected
    assert during == ["지울 공지", "점검 안내", "첫 공지"]
    assert after == ["첫 공지"]


def test_active_notices_are_capped():
    async def scenario():
        engine = await fresh_engine(database_urls()[0].values[0])
        repositories = notice_repositories(make_session_factory(engine))
        try:
            for index in range(ACTIVE_LIMIT + 3):
                await add_notice(repositories, f"공지 {index}", "내용", NOW + timedelta(minutes=index), None)
            return await active_notices(repositories, NOW + timedelta(days=1))
        finally:
            await engine.dispose()

    found = asyncio.run(scenario())
    assert len(found) == ACTIVE_LIMIT
    assert found[0].title == f"공지 {ACTIVE_LIMIT + 2}"


def _seed_notice(settings, title: str, ends_at: datetime | None) -> None:
    async def run():
        engine = make_engine(settings.database_url)
        try:
            repositories = notice_repositories(make_session_factory(engine))
            await add_notice(repositories, title, "오전 2시부터 4시까지 쉽니다.", datetime.now(UTC), ends_at)
        finally:
            await engine.dispose()

    asyncio.run(run())


def test_notices_endpoint_lists_what_is_shown_now_without_login(tmp_path):
    settings = _settings(tmp_path)
    _seed_notice(settings, "점검 안내", datetime.now(UTC) + timedelta(days=1))
    with TestClient(create_app(settings)) as client:
        body = client.get("/v1/notices").json()
    assert [n["title"] for n in body["notices"]] == ["점검 안내"]
    notice = body["notices"][0]
    assert notice["body"] == "오전 2시부터 4시까지 쉽니다."
    assert notice["starts_at"].endswith("Z")
    assert notice["ends_at"].endswith("Z")


def test_notices_endpoint_is_empty_when_there_is_nothing(tmp_path):
    with TestClient(create_app(_settings(tmp_path))) as client:
        assert client.get("/v1/notices").json() == {"notices": []}


def test_support_endpoint_gives_faqs_and_the_contact(tmp_path):
    settings = _settings(tmp_path).model_copy(update={"support_contact": "help@signal.example"})
    with TestClient(create_app(settings)) as client:
        body = client.get("/v1/support").json()
    assert body["contact"] == "help@signal.example"
    assert [f["question"] for f in body["faqs"]] == [f.question for f in FAQS]


def test_support_contact_falls_back_to_the_privacy_contact_and_may_be_empty(tmp_path):
    with TestClient(
        create_app(_settings(tmp_path).model_copy(update={"privacy_contact": "privacy@signal.example"}))
    ) as c:
        assert c.get("/v1/support").json()["contact"] == "privacy@signal.example"
    with TestClient(create_app(_settings(tmp_path))) as c:
        assert c.get("/v1/support").json()["contact"] == ""


def test_faqs_do_not_read_as_advice_to_buy():
    text = " ".join(f.question + f.answer for f in FAQS)
    for word in ("추천합니다", "사세요", "기회", "수익을 보장", "!"):
        assert word not in text
    assert "앞날을 보장하지 않습니다" in text
    assert len(FAQS) >= 5
