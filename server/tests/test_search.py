"""검색 (`GET /v1/symbols?q=`, stock.md 3번, ADR-0022·0025).

순서: 이름·코드가 찾는 말로 시작하는 것 먼저 → 이름 가운데 들어간 것. 그 안에서 조회 수 많은 순 → 이름순.
상장 폐지 종목도 같은 규칙으로 섞인다. SQLite와 MySQL 양쪽에 돈다 (LIKE·이스케이프가 DB마다 다를 수 있어서).
"""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from signals.adapters.db.stock_repo import stock_repositories
from signals.core.database import make_session_factory
from signals.domain.stocks.listing import ListedStock
from signals.services.stock_service import search_stocks
from tests.databases import database_urls, fresh_engine

NOW = datetime(2026, 11, 20, tzinfo=UTC)
TODAY = NOW.date()


def _kr(symbol: str, name: str) -> ListedStock:
    return ListedStock(symbol, name, "KOSPI", "STOCK", True, f"KR7{symbol}00")


STOCKS = [
    _kr("005930", "삼성전자"),
    _kr("006400", "삼성SDI"),
    _kr("207940", "삼성바이오로직스"),
    _kr("028260", "삼성물산"),
    _kr("000810", "삼성화재"),
    _kr("009150", "삼성전기"),
    _kr("010140", "삼성중공업"),
    _kr("001360", "에스디바이오센서"),
    _kr("123456", "100%_테스트"),
    ListedStock("SOXL", "디렉시온 반도체 3배", "AMEX", "ETF", False, "US25459W4583"),
    ListedStock("SOXS", "디렉시온 반도체 인버스 3배", "AMEX", "ETF", False, "US25460E8488"),
]


def _run(url, scenario, delisted: tuple[str, ...] = ()):
    async def go():
        engine = await fresh_engine(url)
        factory = make_session_factory(engine)
        repos = stock_repositories(factory)
        async with repos() as repo:
            await repo.sync_exchange("KOSPI", [s for s in STOCKS if s.exchange == "KOSPI"], NOW)
            await repo.sync_exchange("AMEX", [s for s in STOCKS if s.exchange == "AMEX"], NOW)
            await repo.commit()
        if delisted:
            # 다음 날 목록에서 빠지면 is_listed가 꺼진다
            async with repos() as repo:
                await repo.sync_exchange(
                    "KOSPI", [s for s in STOCKS if s.exchange == "KOSPI" and s.symbol not in delisted], NOW
                )
                await repo.commit()
        try:
            return await scenario(repos)
        finally:
            await engine.dispose()

    return asyncio.run(go())


async def _ids(repos, *symbols):
    async with repos() as repo:
        return {s: (await repo.stock_by_symbol(s)).id for s in symbols}


@pytest.mark.parametrize("url", database_urls())
def test_names_that_start_with_the_query_come_first_then_names_that_contain_it(url):
    async def scenario(repos):
        return [f.name for f in await search_stocks(repos, "바이오", TODAY)]

    # "에스디바이오센서"·"삼성바이오로직스"는 가운데 들어감. 시작하는 것이 없으니 가운데 것끼리 이름순.
    assert _run(url, scenario) == ["삼성바이오로직스", "에스디바이오센서"]


@pytest.mark.parametrize("url", database_urls())
def test_more_viewed_stocks_in_30_days_come_first_within_the_same_group(url):
    async def scenario(repos):
        before = [f.symbol for f in await search_stocks(repos, "삼성", TODAY)]
        ids = await _ids(repos, "028260", "006400")
        async with repos() as repo:
            await repo.add_views({(ids["028260"], TODAY): 5, (ids["006400"], TODAY): 2})
            await repo.add_views({(ids["006400"], TODAY): 1})  # 더한다 (덮어쓰지 않음)
            await repo.commit()
        after = [f.symbol for f in await search_stocks(repos, "삼성", TODAY)]
        return before, after

    before, after = _run(url, scenario)

    assert before == ["006400", "028260", "207940", "009150", "005930", "010140", "000810"]  # 이름순
    assert after[:2] == ["028260", "006400"]  # 5회, 3회
    assert after[2:] == ["207940", "009150", "005930", "010140", "000810"]


@pytest.mark.parametrize("url", database_urls())
def test_code_and_ticker_match_from_the_start_ignoring_case(url):
    async def scenario(repos):
        return (
            [f.symbol for f in await search_stocks(repos, "0059", TODAY)],
            [f.symbol for f in await search_stocks(repos, "soxl", TODAY)],
            [(f.symbol, f.market, f.exchange) for f in await search_stocks(repos, "SOX", TODAY)],
            [f.symbol for f in await search_stocks(repos, "5930", TODAY)],  # 코드는 가운데 일치를 하지 않는다
        )

    codes, lower, sox, middle = _run(url, scenario)

    assert codes == ["005930"]
    assert lower == ["SOXL"]
    assert sox == [("SOXL", "US", "AMEX"), ("SOXS", "US", "AMEX")]
    assert middle == []


@pytest.mark.parametrize("url", database_urls())
def test_percent_and_underscore_are_searched_as_plain_letters(url):
    async def scenario(repos):
        return (
            [f.name for f in await search_stocks(repos, "%", TODAY)],
            [f.name for f in await search_stocks(repos, "_", TODAY)],
            [f.name for f in await search_stocks(repos, "!", TODAY)],
        )

    assert _run(url, scenario) == (["100%_테스트"], ["100%_테스트"], [])


@pytest.mark.parametrize("url", database_urls())
def test_delisted_stocks_are_mixed_in_with_the_same_order_and_marked(url):
    async def scenario(repos):
        return [(f.name, f.is_listed) for f in await search_stocks(repos, "삼성전", TODAY)]

    assert _run(url, scenario, delisted=("009150",)) == [("삼성전기", False), ("삼성전자", True)]


@pytest.mark.parametrize("url", database_urls())
def test_blank_query_returns_nothing_and_limit_is_kept(url):
    async def scenario(repos):
        return await search_stocks(repos, "   ", TODAY), len(await search_stocks(repos, "삼성", TODAY, limit=3))

    assert _run(url, scenario) == ([], 3)


@pytest.mark.parametrize("url", database_urls())
def test_only_the_last_30_days_of_views_count_and_old_days_can_be_dropped(url):
    """누적이면 오래전 화제였던 종목이 계속 위에 남는다 (ADR-0005). 오늘 포함 30일만 센다."""

    async def scenario(repos):
        ids = await _ids(repos, "005930", "006400")
        async with repos() as repo:
            await repo.add_views(
                {
                    (ids["005930"], TODAY - timedelta(days=30)): 100,  # 31일 전: 빠진다
                    (ids["006400"], TODAY - timedelta(days=29)): 1,  # 30일째: 들어간다
                }
            )
            await repo.commit()
        order = [f.symbol for f in await search_stocks(repos, "삼성전자", TODAY)] + [
            f.symbol for f in await search_stocks(repos, "삼성", TODAY)
        ][:1]
        async with repos() as repo:
            dropped = await repo.drop_views_before(TODAY - timedelta(days=29))
            await repo.commit()
        return order, dropped

    order, dropped = _run(url, scenario)

    assert order == ["005930", "006400"]  # 006400(1회)이 31일 전 100회인 005930보다 위
    assert dropped == 1
