"""종목 상세 조회 수 (ADR-0025). 같은 사람의 반복은 하루에 한 번만 세고, 배치가 stocks.view_count에 더한다.

Redis 어댑터 테스트는 SIGNAL_TEST_REDIS_URL이 있을 때만 실제 Redis에 돈다 (MySQL과 같은 방식, tests/databases.py).
테스트가 그 DB를 비우므로 0번이 아닌 DB만 받는다 (예: redis://127.0.0.1:6380/15).
"""

import asyncio
import os
from datetime import UTC, date, datetime
from urllib.parse import urlparse

import pytest

from signals.adapters.db.stock_repo import stock_repositories
from signals.adapters.db.tables import create_tables
from signals.core.database import make_engine, make_session_factory
from signals.domain.stocks.listing import ListedStock
from signals.services.ports import ViewCounterError
from signals.services.stock_service import search_stocks
from signals.services.view_service import device_viewer_key, flush_views, record_view, viewer_key

DAY = date(2026, 11, 20)
REDIS_URL = os.environ.get("SIGNAL_TEST_REDIS_URL")


class FakeCounter:
    """Redis 대신. 하루·종목별 본 사람 집합과 아직 옮기지 않은 숫자."""

    def __init__(self, broken: bool = False) -> None:
        self.seen: dict[tuple[date, int], set[str]] = {}
        self.counts: dict[tuple[int, date], int] = {}
        self.broken = broken

    async def record(self, stock_id, viewer, day):
        if self.broken:
            raise ViewCounterError("조회 수를 세지 못했습니다: 연결 거부")
        people = self.seen.setdefault((day, stock_id), set())
        if viewer in people:
            return False
        people.add(viewer)
        self.counts[(stock_id, day)] = self.counts.get((stock_id, day), 0) + 1
        return True

    async def take(self):
        if self.broken:
            raise ViewCounterError("조회 수를 꺼내지 못했습니다: 연결 거부")
        taken, self.counts = self.counts, {}
        return taken


def test_the_same_person_counts_once_a_day_and_a_broken_counter_only_logs():
    async def go():
        counter, logs = FakeCounter(), []
        me, you = viewer_key("member-1"), viewer_key("member-2")
        results = [
            await record_view(counter, 7, me, DAY, logs.append),
            await record_view(counter, 7, me, DAY, logs.append),  # 새로고침
            await record_view(counter, 7, you, DAY, logs.append),
            await record_view(counter, 7, me, date(2026, 11, 21), logs.append),  # 다음 날
        ]
        broken = await record_view(FakeCounter(broken=True), 7, me, DAY, logs.append)
        nothing = await record_view(None, 7, me, DAY, logs.append)  # Redis를 안 쓰는 설정
        return results, counter.counts, broken, nothing, logs

    results, counts, broken, nothing, logs = asyncio.run(go())

    assert results == [True, False, True, True]
    assert counts == {(7, DAY): 2, (7, date(2026, 11, 21)): 1}
    assert (broken, nothing) == (False, False)
    assert logs == ["조회 수를 세지 못했습니다: 연결 거부"]


def test_viewer_key_hides_the_member_id_but_is_stable():
    assert viewer_key("member-1") == viewer_key("member-1")
    assert viewer_key("member-1") != viewer_key("member-2")
    assert "member-1" not in viewer_key("member-1")
    # 회원 ID와 기기 ID가 우연히 같은 글자여도 다른 사람으로 친다
    assert device_viewer_key("member-1") != viewer_key("member-1")


def test_flush_adds_counts_to_stocks_and_search_order_follows(tmp_path):
    async def go():
        engine = make_engine("sqlite+aiosqlite:///:memory:")
        await create_tables(engine)
        repos = stock_repositories(make_session_factory(engine))
        async with repos() as repo:
            await repo.sync_exchange(
                "KOSPI",
                [
                    ListedStock("005930", "삼성전자", "KOSPI", "STOCK", True, "KR7005930003"),
                    ListedStock("006400", "삼성SDI", "KOSPI", "STOCK", True, "KR7006400006"),
                ],
                datetime(2026, 11, 20, tzinfo=UTC),
            )
            await repo.commit()
            samsung = (await repo.stock_by_symbol("005930")).id
        counter, logs = FakeCounter(), []
        for n in range(3):
            await record_view(counter, samsung, viewer_key(f"m{n}"), DAY, logs.append)
        moved = await flush_views(counter, repos, DAY, logs.append)
        again = await flush_views(counter, repos, DAY, logs.append)  # 꺼냈으니 0
        broken = await flush_views(FakeCounter(broken=True), repos, DAY, logs.append)
        order = [f.symbol for f in await search_stocks(repos, "삼성", DAY)]
        await engine.dispose()
        return moved, again, broken, order, logs

    moved, again, broken, order, logs = asyncio.run(go())

    assert (moved, again, broken) == (3, 0, 0)
    assert order == ["005930", "006400"]  # 이름순이면 삼성SDI가 먼저지만 조회 수가 앞선다
    assert logs[0] == "조회 수 1종목 3회를 날짜별로 더함, 30일 지난 0줄 지움"
    assert "다음 번에 옮긴다" in logs[-1]


@pytest.mark.skipif(not REDIS_URL, reason="SIGNAL_TEST_REDIS_URL가 없어 Redis는 건너뜀")
def test_redis_counter_dedupes_with_a_day_set_and_take_empties_the_counts():
    from redis.asyncio import Redis

    from signals.adapters.cache.redis_views import RedisViewCounter

    assert urlparse(REDIS_URL).path.lstrip("/") not in ("", "0"), "테스트가 DB를 비우므로 0번이 아닌 DB만 쓴다"

    async def go():
        raw = Redis.from_url(REDIS_URL)
        await raw.flushdb()
        counter = RedisViewCounter(REDIS_URL)
        me, you = viewer_key("m1"), viewer_key("m2")
        recorded = [
            await counter.record(7, me, DAY),
            await counter.record(7, me, DAY),
            await counter.record(7, you, DAY),
            await counter.record(8, me, DAY),
        ]
        ttl = await raw.ttl(f"views:seen:{DAY.isoformat()}:7")
        first = await counter.take()
        second = await counter.take()
        # 많이 몰릴 때: 100명이 동시에 같은 종목을 연다
        await asyncio.gather(*(counter.record(9, viewer_key(f"p{n}"), DAY) for n in range(100)))
        burst = await counter.take()
        await counter.close()
        await raw.flushdb()
        await raw.aclose()
        return recorded, ttl, first, second, burst

    recorded, ttl, first, second, burst = asyncio.run(go())

    assert recorded == [True, False, True, True]
    assert 0 < ttl <= 2 * 24 * 3600
    assert first == {(7, DAY): 2, (8, DAY): 1}
    assert second == {}
    assert burst == {(9, DAY): 100}


def test_redis_counter_raises_view_counter_error_when_redis_is_down():
    from signals.adapters.cache.redis_views import RedisViewCounter

    async def go():
        counter = RedisViewCounter("redis://127.0.0.1:1/15")  # 아무도 듣지 않는 포트
        try:
            with pytest.raises(ViewCounterError):
                await counter.record(7, viewer_key("m1"), DAY)
            with pytest.raises(ViewCounterError):
                await counter.take()
        finally:
            await counter.close()

    asyncio.run(go())
