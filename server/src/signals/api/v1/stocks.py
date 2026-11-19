"""종목 HTTP 엔드포인트. 지금은 차트(일봉만)."""

from datetime import UTC, date, datetime

from fastapi import APIRouter, HTTPException, Query

from signals.api.v1.schemas import ChartBar, ChartResponse
from signals.domain.checking.market import market_of
from signals.services.chart_service import MAX_PAGE_SIZE, PAGE_SIZE, ChartUnavailable, StockNotFound, daily_chart
from signals.services.ports import CandleRepositoryFactory, MarketDataSource, StockRepositoryFactory


def stock_router(
    stocks: StockRepositoryFactory, candles: CandleRepositoryFactory, source: MarketDataSource
) -> APIRouter:
    router = APIRouter()

    @router.get("/v1/symbols/{symbol}/chart", response_model=ChartResponse)
    async def chart(
        symbol: str,
        before: date | None = Query(
            None, description="이 거래일보다 이전(이 날은 빼고)을 준다. 응답의 next_before를 그대로 넘긴다."
        ),
        limit: int = Query(PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    ) -> ChartResponse:
        try:
            stock, page = await daily_chart(symbol, before, limit, stocks, candles, source, datetime.now(UTC))
        except StockNotFound:
            raise HTTPException(status_code=404, detail=f"종목을 찾을 수 없습니다: {symbol}") from None
        except ChartUnavailable:
            raise HTTPException(status_code=503, detail="시세를 받지 못했습니다. 잠시 뒤 다시 시도해 주세요.") from None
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
