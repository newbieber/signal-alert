"""종목 HTTP 엔드포인트: 검색(`/v1/symbols?q=`)과 차트(일봉만). 둘 다 로그인 없이 부른다 (ADR-0026).

차트 첫 쪽을 주면 응답을 보낸 뒤 조회 수를 센다 (ADR-0025). 세기가 느리거나 실패해도 차트 응답은 기다리지 않는다.
"""

from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Query

from signals.api.v1.schemas import ChartBar, ChartResponse, SearchItem, SearchResponse
from signals.domain.checking.market import market_of
from signals.services.chart_service import MAX_PAGE_SIZE, PAGE_SIZE, ChartUnavailable, StockNotFound, daily_chart
from signals.services.ports import CandleRepositoryFactory, MarketDataSource, StockRepositoryFactory, ViewCounter
from signals.services.schedule import log
from signals.services.stock_service import SEARCH_LIMIT, search_stocks
from signals.services.view_service import record_view

# 요청의 로그인 토큰·기기 ID로 "누가 봤나"(해시)를 알아낸다. 둘 다 없거나 알아볼 수 없으면 None(세지 않음).
IdentifyViewer = Callable[[str | None, str | None], Awaitable[str | None]]


def stock_router(
    stocks: StockRepositoryFactory,
    candles: CandleRepositoryFactory,
    source: MarketDataSource,
    views: ViewCounter | None = None,
    identify: IdentifyViewer | None = None,
) -> APIRouter:
    router = APIRouter()

    @router.get("/v1/symbols", response_model=SearchResponse)
    async def search(
        q: str = Query(
            ...,
            min_length=1,
            max_length=50,
            description="종목 이름 일부, 한국 코드 6자리, 미국 티커. 대소문자 구분 없음",
        ),
        limit: int = Query(SEARCH_LIMIT, ge=1, le=50),
    ) -> SearchResponse:
        found = await search_stocks(stocks, q, datetime.now(UTC).date(), limit)
        return SearchResponse(
            results=[
                SearchItem(symbol=f.symbol, name=f.name, market=f.market, exchange=f.exchange, is_listed=f.is_listed)
                for f in found
            ]
        )

    @router.get("/v1/symbols/{symbol}/chart", response_model=ChartResponse)
    async def chart(
        symbol: str,
        background: BackgroundTasks,
        before: date | None = Query(
            None, description="이 거래일보다 이전(이 날은 빼고)을 준다. 응답의 next_before를 그대로 넘긴다."
        ),
        limit: int = Query(PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
        authorization: Annotated[str | None, Header()] = None,
        x_device_id: Annotated[str | None, Header()] = None,
    ) -> ChartResponse:
        try:
            stock, page = await daily_chart(symbol, before, limit, stocks, candles, source, datetime.now(UTC))
        except StockNotFound:
            raise HTTPException(status_code=404, detail=f"종목을 찾을 수 없습니다: {symbol}") from None
        except ChartUnavailable:
            raise HTTPException(status_code=503, detail="시세를 받지 못했습니다. 잠시 뒤 다시 시도해 주세요.") from None
        if before is None and views is not None and identify is not None:
            # 처음 연 쪽만 센다. 과거로 밀 때마다 세면 한 번 본 것을 여러 번 센다.
            background.add_task(_count_view, views, identify, stock.id, authorization, x_device_id)
        return ChartResponse(
            symbol=stock.symbol,
            name=stock.name,
            market=market_of(stock.symbol),
            is_listed=stock.is_listed,
            currency=page.bars[-1].currency if page.bars else None,
            candles=[
                ChartBar(
                    session_date=bar.session_date,
                    open=float(bar.open),
                    high=float(bar.high),
                    low=float(bar.low),
                    close=float(bar.close),
                    volume=bar.volume,
                )
                for bar in page.bars
            ],
            next_before=page.next_before,
            backfilled=page.backfilled,
        )

    return router


async def _count_view(
    views: ViewCounter, identify: IdentifyViewer, stock_id: int, authorization: str | None, device_id: str | None
) -> None:
    viewer = await identify(authorization, device_id)
    if viewer is None:
        return
    await record_view(views, stock_id, viewer, datetime.now(UTC).date(), log)
