"""Taskiq 작업. 기본 브로커는 프로세스 안 메모리다."""

from taskiq import InMemoryBroker

broker = InMemoryBroker(await_inplace=True)

_settings = None
_session_factory = None
_market_data = None


def configure(settings, session_factory, market_data) -> None:
    global _settings, _session_factory, _market_data
    _settings = settings
    _session_factory = session_factory
    _market_data = market_data


@broker.task
async def run_daily_check() -> list[str]:
    if _settings is None or _session_factory is None or _market_data is None:
        raise RuntimeError("작업에 설정이 없습니다.")
    from signals.services import check_service

    return await check_service.execute_check(_settings, _session_factory, _market_data)
