"""알림 요청을 넣고 뺀다. 지금은 CLI(--add-alert, --remove-alert)가 부른다 (ADR-0022).

종목은 종목 목록(stocks)에 있어야 넣을 수 있다. 상장 폐지된 종목은 담을 수 없다(stock.md 5번과 같은 규칙).
매매법은 판정 규칙이 있는 것을 모두 넣는다. 지금은 후지모토 하나다.
회원별 요청은 plan.md 12번 4~6단계에서 즐겨찾기·수치와 같이 붙인다.
"""

from datetime import datetime

from signals.domain.checking.catalog import ready_systems
from signals.services.ports import AlertRequestRepositoryFactory


class AlertRequestRejected(Exception):
    """종목이 목록에 없거나 상장 폐지라서 넣지 않았을 때 던진다. 메시지는 사람이 읽는 이유다."""


async def add_alert(repositories: AlertRequestRepositoryFactory, symbol: str, now: datetime) -> list[str]:
    """그 종목에 판정 규칙이 있는 매매법마다 요청을 넣는다. 새로 넣은 매매법 이름을 돌려준다."""
    async with repositories() as repository:
        stock = await repository.stock_by_symbol(symbol)
        if stock is None:
            raise AlertRequestRejected(
                f"{symbol}: 종목 목록에 없습니다. 코드를 확인하거나 --sync-stocks를 먼저 돌리세요."
            )
        if not stock.is_listed:
            raise AlertRequestRejected(f"{symbol} {stock.name}: 상장 폐지된 종목이라 담을 수 없습니다.")
        added = [system.key for system in ready_systems() if await repository.add(stock.id, system.key, now)]
        await repository.commit()
    return added


async def remove_alert(repositories: AlertRequestRepositoryFactory, symbol: str) -> int:
    """그 종목의 요청을 모두 뺀다. 뺀 수를 돌려준다. 목록에 없는 종목이면 0이다."""
    async with repositories() as repository:
        stock = await repository.stock_by_symbol(symbol)
        if stock is None:
            return 0
        removed = await repository.remove(stock.id)
        await repository.commit()
    return removed
