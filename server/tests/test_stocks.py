"""종목 목록(stocks) 받기: 거래소 목록으로 넣고 고치고, 빠진 종목은 지우지 않고 is_listed만 끈다 (ADR-0022)."""

import asyncio
from datetime import UTC, datetime

import httpx
import pytest
from sqlalchemy import select

from signals.adapters.db.alert_request_repo import SqlAlchemyAlertRequests, alert_request_repositories
from signals.adapters.db.stock_repo import stock_repositories
from signals.adapters.db.tables import StockRow, create_tables
from signals.adapters.market_data.toss import TossError, TossMarketData, parse_listed
from signals.core.database import make_engine, make_session_factory
from signals.domain.stocks.listing import ListedStock
from signals.services.alert_request_service import AlertRequestRejected, add_alert, remove_alert
from signals.services.ports import MarketDataError
from signals.services.stock_service import sync_stocks

DAY1 = datetime(2026, 11, 16, 0, tzinfo=UTC)
DAY2 = datetime(2026, 11, 17, 0, tzinfo=UTC)


def _stock(symbol: str, name: str, exchange: str = "KOSPI") -> ListedStock:
    return ListedStock(
        symbol=symbol,
        name=name,
        exchange=exchange,
        security_type="STOCK",
        is_common_share=True,
        isin_code=f"KR7{symbol}003",
    )


class FakeStockList:
    def __init__(self, listings: dict[str, list[ListedStock]], failing: frozenset[str] = frozenset()) -> None:
        self._listings = listings
        self._failing = failing

    async def fetch_listed(self, exchange: str) -> list[ListedStock]:
        if exchange in self._failing:
            raise MarketDataError("연결 실패")
        return self._listings.get(exchange, [])


async def _sync_days(*days: tuple[datetime, FakeStockList], exchanges=("KOSPI", "KOSDAQ")):
    engine = make_engine("sqlite+aiosqlite:///:memory:")
    await create_tables(engine)
    factory = make_session_factory(engine)
    lines: list[str] = []
    for at, source in days:
        lines += await sync_stocks(source, stock_repositories(factory), at, lambda _: None, exchanges)
    async with factory() as session:
        rows = {row.symbol: row for row in await session.scalars(select(StockRow))}
    await engine.dispose()
    return lines, rows


def test_first_sync_adds_every_stock_as_listed():
    source = FakeStockList({"KOSPI": [_stock("005930", "삼성전자"), _stock("000660", "SK하이닉스")]})
    lines, rows = asyncio.run(_sync_days((DAY1, source)))
    assert lines[0] == "KOSPI 2개: 추가 2, 변경 0, 티커 변경 0, 상장 폐지 0"
    assert rows["005930"].name == "삼성전자"
    assert rows["005930"].market == "KR"
    assert rows["005930"].is_listed is True
    assert rows["005930"].updated_at == DAY1


def test_stock_missing_the_next_day_is_kept_but_not_listed():
    day1 = FakeStockList({"KOSPI": [_stock("005930", "삼성전자"), _stock("000660", "SK하이닉스")]})
    day2 = FakeStockList({"KOSPI": [_stock("005930", "삼성전자")]})
    lines, rows = asyncio.run(_sync_days((DAY1, day1), (DAY2, day2)))
    assert "KOSPI 1개: 추가 0, 변경 0, 티커 변경 0, 상장 폐지 1" in lines
    assert rows["000660"].is_listed is False
    assert rows["000660"].updated_at == DAY2
    assert rows["005930"].updated_at == DAY1  # 바뀐 것이 없으면 시각도 그대로


def test_renamed_stock_is_updated_in_place():
    day1 = FakeStockList({"KOSPI": [_stock("005930", "삼성전자")]})
    day2 = FakeStockList({"KOSPI": [_stock("005930", "삼성전자우")]})
    lines, rows = asyncio.run(_sync_days((DAY1, day1), (DAY2, day2)))
    assert "KOSPI 1개: 추가 0, 변경 1, 티커 변경 0, 상장 폐지 0" in lines
    assert rows["005930"].name == "삼성전자우"
    assert len(rows) == 1


def test_stock_moving_from_kosdaq_to_kospi_stays_listed():
    day1 = FakeStockList({"KOSDAQ": [_stock("247540", "에코프로비엠", "KOSDAQ")]})
    day2 = FakeStockList(
        {
            "KOSPI": [_stock("247540", "에코프로비엠", "KOSPI")],
            "KOSDAQ": [_stock("091990", "셀트리온헬스케어", "KOSDAQ")],
        }
    )
    _, rows = asyncio.run(_sync_days((DAY1, day1), (DAY2, day2)))
    assert rows["247540"].exchange == "KOSPI"
    assert rows["247540"].is_listed is True


def _us(symbol: str, isin: str) -> ListedStock:
    return ListedStock(
        symbol=symbol, name=symbol, exchange="NASDAQ", security_type="STOCK", is_common_share=True, isin_code=isin
    )


META_ISIN = "US30303M1027"


def test_ticker_change_keeps_the_same_row_found_by_isin():
    day1 = FakeStockList({"NASDAQ": [_us("FB", META_ISIN)]})
    day2 = FakeStockList({"NASDAQ": [_us("META", META_ISIN)]})
    lines, rows = asyncio.run(_sync_days((DAY1, day1), (DAY2, day2), exchanges=("NASDAQ",)))
    assert "NASDAQ 1개: 추가 0, 변경 0, 티커 변경 1, 상장 폐지 0" in lines
    assert set(rows) == {"META"}
    assert rows["META"].id == 1  # FB였던 행 그대로
    assert rows["META"].is_listed is True
    assert rows["META"].updated_at == DAY2


def test_ticker_change_is_not_guessed_when_isin_is_ambiguous():
    """같은 isin_code로 새 종목이 둘 오면 어느 쪽인지 모르므로 맞추지 않는다: 옛 행은 끄고 둘 다 새로 넣는다."""
    day1 = FakeStockList({"NASDAQ": [_us("FB", META_ISIN)]})
    day2 = FakeStockList({"NASDAQ": [_us("META", META_ISIN), _us("META2", META_ISIN)]})
    lines, rows = asyncio.run(_sync_days((DAY1, day1), (DAY2, day2), exchanges=("NASDAQ",)))
    assert "NASDAQ 2개: 추가 2, 변경 0, 티커 변경 0, 상장 폐지 1" in lines
    assert rows["FB"].is_listed is False


def test_ticker_change_is_not_guessed_without_isin():
    day1 = FakeStockList({"NASDAQ": [_us("FB", "")]})
    day2 = FakeStockList({"NASDAQ": [_us("META", "")]})
    _, rows = asyncio.run(_sync_days((DAY1, day1), (DAY2, day2), exchanges=("NASDAQ",)))
    assert rows["FB"].is_listed is False
    assert rows["META"].id != rows["FB"].id


def test_stock_still_listed_under_old_symbol_is_not_taken_over():
    """옛 symbol이 오늘 목록에도 있으면 티커가 바뀐 게 아니다. 같은 isin_code라도 그 행을 가져가지 않는다."""
    day1 = FakeStockList({"NASDAQ": [_us("FB", META_ISIN)]})
    day2 = FakeStockList({"NASDAQ": [_us("FB", META_ISIN), _us("META", META_ISIN)]})
    _, rows = asyncio.run(_sync_days((DAY1, day1), (DAY2, day2), exchanges=("NASDAQ",)))
    assert rows["FB"].is_listed is True
    assert rows["META"].id != rows["FB"].id


def test_failed_exchange_keeps_yesterday_list():
    day1 = FakeStockList({"KOSPI": [_stock("005930", "삼성전자")]})
    day2 = FakeStockList({}, failing=frozenset({"KOSPI"}))
    lines, rows = asyncio.run(_sync_days((DAY1, day1), (DAY2, day2)))
    assert "KOSPI 목록 실패, 어제 목록 유지: 연결 실패" in lines
    assert rows["005930"].is_listed is True


def test_empty_list_is_treated_as_failure():
    day1 = FakeStockList({"KOSPI": [_stock("005930", "삼성전자")]})
    day2 = FakeStockList({"KOSPI": []})
    lines, rows = asyncio.run(_sync_days((DAY1, day1), (DAY2, day2)))
    assert "KOSPI 목록이 비어 있음, 어제 목록 유지" in lines
    assert rows["005930"].is_listed is True


def test_toss_listing_is_parsed_into_listed_stocks():
    payload = {
        "result": [
            {
                "symbol": "005930",
                "name": "삼성전자",
                "securityType": "STOCK",
                "isCommonShare": True,
                "isinCode": "KR7005930003",
            }
        ]
    }
    [stock] = parse_listed(payload, "KOSPI")
    assert stock == _stock("005930", "삼성전자")
    assert stock.market == "KR"


def test_toss_listing_without_a_required_field_is_an_error():
    with pytest.raises(TossError):
        parse_listed({"result": [{"symbol": "005930"}]}, "KOSPI")


def test_toss_asks_stocks_all_with_market_and_active_status():
    asked: list[httpx.URL] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/token"):
            return httpx.Response(200, json={"access_token": "t1"})
        asked.append(request.url)
        return httpx.Response(200, json={"result": []})

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await TossMarketData("id", "secret", http=client).fetch_listed("NASDAQ")

    assert asyncio.run(scenario()) == []
    assert asked[0].path == "/api/v1/stocks/all"
    assert asked[0].params["market"] == "NASDAQ"
    assert asked[0].params["status"] == "ACTIVE"


async def _with_stocks(listing: list[ListedStock], scenario):
    """종목 목록을 한 번 받은 DB에서 scenario(세션 팩토리)를 돌린다."""
    engine = make_engine("sqlite+aiosqlite:///:memory:")
    await create_tables(engine)
    factory = make_session_factory(engine)
    await sync_stocks(FakeStockList({"KOSPI": listing}), stock_repositories(factory), DAY1, lambda _: None, ("KOSPI",))
    try:
        return await scenario(factory)
    finally:
        await engine.dispose()


def test_added_alert_requests_every_ready_method_in_added_order():
    async def scenario(factory):
        repositories = alert_request_repositories(factory)
        added = await add_alert(repositories, "000660", DAY2)
        await add_alert(repositories, "005930", DAY2)
        return added, await SqlAlchemyAlertRequests(factory).list_requests()

    added, requests = asyncio.run(
        _with_stocks([_stock("005930", "삼성전자"), _stock("000660", "SK하이닉스")], scenario)
    )
    assert added == ["fujimoto"]
    assert [request.symbol for request in requests] == ["000660", "005930"]
    assert all(request.conditions is None for request in requests)


def test_adding_the_same_alert_twice_keeps_one():
    async def scenario(factory):
        repositories = alert_request_repositories(factory)
        await add_alert(repositories, "005930", DAY2)
        again = await add_alert(repositories, "005930", DAY2)
        return again, await SqlAlchemyAlertRequests(factory).list_requests()

    again, requests = asyncio.run(_with_stocks([_stock("005930", "삼성전자")], scenario))
    assert again == []
    assert len(requests) == 1


def test_alert_for_unknown_stock_is_rejected():
    async def scenario(factory):
        with pytest.raises(AlertRequestRejected, match="종목 목록에 없습니다"):
            await add_alert(alert_request_repositories(factory), "NOPE", DAY2)

    asyncio.run(_with_stocks([_stock("005930", "삼성전자")], scenario))


def test_alert_for_delisted_stock_is_rejected():
    async def scenario(factory):
        # 둘째 날 목록에서 빠져 상장 폐지가 된다.
        await sync_stocks(
            FakeStockList({"KOSPI": [_stock("000660", "SK하이닉스")]}),
            stock_repositories(factory),
            DAY2,
            lambda _: None,
            ("KOSPI",),
        )
        with pytest.raises(AlertRequestRejected, match="상장 폐지"):
            await add_alert(alert_request_repositories(factory), "005930", DAY2)

    asyncio.run(_with_stocks([_stock("005930", "삼성전자"), _stock("000660", "SK하이닉스")], scenario))


def test_alert_request_follows_ticker_change():
    """FB에 건 알림 요청은 META로 바뀐 다음 날 META를 검사한다. 요청 행은 고치지 않는다."""

    async def scenario(factory):
        await sync_stocks(
            FakeStockList({"NASDAQ": [_us("FB", META_ISIN)]}),
            stock_repositories(factory),
            DAY1,
            lambda _: None,
            ("NASDAQ",),
        )
        await add_alert(alert_request_repositories(factory), "FB", DAY1)
        await sync_stocks(
            FakeStockList({"NASDAQ": [_us("META", META_ISIN)]}),
            stock_repositories(factory),
            DAY2,
            lambda _: None,
            ("NASDAQ",),
        )
        return await SqlAlchemyAlertRequests(factory).list_requests()

    requests = asyncio.run(_with_stocks([_stock("005930", "삼성전자")], scenario))
    assert [request.symbol for request in requests] == ["META"]


def test_removing_alert_takes_it_out_of_the_check():
    async def scenario(factory):
        repositories = alert_request_repositories(factory)
        await add_alert(repositories, "005930", DAY2)
        removed = await remove_alert(repositories, "005930")
        missing = await remove_alert(repositories, "NOPE")
        return removed, missing, await SqlAlchemyAlertRequests(factory).list_requests()

    removed, missing, requests = asyncio.run(_with_stocks([_stock("005930", "삼성전자")], scenario))
    assert (removed, missing, requests) == (1, 0, ())
