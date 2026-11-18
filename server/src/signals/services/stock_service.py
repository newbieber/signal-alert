"""거래소마다 상장 종목 목록을 받아 종목 목록(stocks)을 새로 맞춘다. 하루 한 번이면 된다 (ADR-0022).

검색은 저장해 둔 목록만 읽으므로, 여기서 토스가 실패해도 검색은 멈추지 않고 어제 목록으로 돈다.
지금은 `uv run signal --sync-stocks`로 손으로 돌리고, 배치(plan.md 12번 2-1단계)가 생기면 매일 부른다.
"""

from collections.abc import Callable
from datetime import datetime

from signals.domain.stocks.listing import EXCHANGES
from signals.services.ports import MarketDataError, StockListSource, StockRepositoryFactory


async def sync_stocks(
    source: StockListSource,
    repositories: StockRepositoryFactory,
    now: datetime,
    write: Callable[[str], None],
    exchanges: tuple[str, ...] = tuple(EXCHANGES),
) -> list[str]:
    recorded: list[str] = []

    def emit(message: str) -> None:
        recorded.append(message)
        write(message)

    for exchange in exchanges:
        try:
            stocks = await source.fetch_listed(exchange)
        except MarketDataError as error:
            # 받지 못한 거래소는 건드리지 않는다. 여기서 상장 폐지로 처리하면 그 거래소 종목이 모두 사라진다.
            emit(f"{exchange} 목록 실패, 어제 목록 유지: {error}")
            continue
        if not stocks:
            # 빈 목록도 실패로 본다. 거래소 하나가 하루 만에 통째로 상장 폐지될 일은 없다.
            emit(f"{exchange} 목록이 비어 있음, 어제 목록 유지")
            continue
        async with repositories() as repository:
            added, updated, renamed, delisted = await repository.sync_exchange(exchange, stocks, now)
            await repository.commit()
        emit(f"{exchange} {len(stocks)}개: 추가 {added}, 변경 {updated}, 티커 변경 {renamed}, 상장 폐지 {delisted}")
    return recorded
