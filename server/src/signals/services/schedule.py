"""매일 한 번 정해진 시각에 검사 작업을 넣는 스케줄러."""

import asyncio
from datetime import datetime, time, timedelta

from signals.domain.checking.market import SEOUL

# 서버가 매일 일봉을 검사하는 시각(한국 시간). 미국 정규장 마감(서머타임 06:00, 겨울 07:00 직전) 뒤로 잡았다.
# 시장 규칙이라 설정 값이 아니라 코드에 둔다 (ADR-0018). 회원별 알림 수신 시각은 이 값과 별개로,
# 나중에 앱이 보낸 local_time + IANA 시간대로 회원 설정에 저장한다 (conventions 7-1).
CHECK_AT = time(7, 10)


def log(message: str) -> None:
    now = datetime.now(SEOUL)
    print(f"{now:%Y-%m-%d %H:%M:%S} {message}", flush=True)


def next_run(run_at: time, now: datetime) -> datetime:
    local = now.astimezone(SEOUL)
    target = local.replace(hour=run_at.hour, minute=run_at.minute, second=0, microsecond=0)
    if target <= local:
        target += timedelta(days=1)
    return target


async def schedule_loop(stop: asyncio.Event, run, check_at: time = CHECK_AT) -> None:
    """다음 검사 시각까지 기다렸다가 작업을 넣는다. 서버를 켜자마자 슬랙을 보내지는 않는다."""
    while not stop.is_set():
        upcoming = next_run(check_at, datetime.now(SEOUL))
        log(f"다음 확인 {upcoming:%Y-%m-%d %H:%M} 한국시간")
        wait = max(0.0, (upcoming - datetime.now(SEOUL)).total_seconds())
        try:
            await asyncio.wait_for(stop.wait(), timeout=wait)
            return
        except TimeoutError:
            await run()
