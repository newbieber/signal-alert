"""Taskiq 작업. 기본 브로커는 프로세스 안 메모리다.

await_inplace=True라서 .kiq()는 같은 프로세스에서 바로 실행된다. 즉 지금은 함수 호출과 같다.
실제 브로커를 붙일지는 ADR-0002 "다시 볼 때"에 있다.
"""

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import async_sessionmaker
from taskiq import InMemoryBroker

from signals.adapters.db.symbol_repo import symbol_repositories
from signals.services.ports import MarketDataSource, Notifier

broker = InMemoryBroker(await_inplace=True)


@dataclass(frozen=True)
class Wiring:
    session_factory: async_sessionmaker
    market_data: MarketDataSource
    notifier: Notifier


_wiring: Wiring | None = None


def configure(session_factory: async_sessionmaker, market_data: MarketDataSource, notifier: Notifier) -> None:
    global _wiring
    _wiring = Wiring(session_factory, market_data, notifier)


@broker.task
async def run_daily_check() -> list[str]:
    if _wiring is None:
        raise RuntimeError("작업에 설정이 없습니다.")
    from signals.services import check_service

    return await check_service.execute_check(
        symbol_repositories(_wiring.session_factory), _wiring.market_data, _wiring.notifier
    )
