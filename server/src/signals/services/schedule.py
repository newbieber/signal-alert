"""매일 한 번 확인 작업을 넣는 시계."""

import asyncio
from datetime import datetime, time, timedelta

from hujimoto.domain.checking.market import SEOUL
from hujimoto.core.config import Settings


def log(message: str) -> None:
    now = datetime.now(SEOUL)
    print(f"{now:%Y-%m-%d %H:%M:%S} {message}", flush=True)


def next_run(run_at: time, now: datetime) -> datetime:
    local = now.astimezone(SEOUL)
    target = local.replace(hour=run_at.hour, minute=run_at.minute, second=0, microsecond=0)
    if target <= local:
        target += timedelta(days=1)
    return target


async def schedule_loop(settings: Settings, stop: asyncio.Event, run) -> None:
    """다음 시각까지 기다린 뒤에 작업을 넣는다. 켜자마자 슬랙을 보내지 않는다."""
    while not stop.is_set():
        upcoming = next_run(settings.run_at, datetime.now(SEOUL))
        log(f"다음 확인 {upcoming:%Y-%m-%d %H:%M} 한국시간")
        wait = max(0.0, (upcoming - datetime.now(SEOUL)).total_seconds())
        try:
            await asyncio.wait_for(stop.wait(), timeout=wait)
            return
        except TimeoutError:
            await run()
