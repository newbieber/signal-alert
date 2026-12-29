"""요청 횟수를 이 프로세스의 메모리에서 센다 (RateCounter, ADR-0040).

Redis를 쓰지 않을 때의 구현체다. 서버가 한 대일 때만 정확하다. 여러 대면 대마다 따로 세므로 한도가 대수만큼 늘어난다.
"""

import time
from collections.abc import Callable

# 이만큼 쌓이면 끝난 창을 치운다. 주소가 계속 바뀌며 들어와도 메모리가 끝없이 늘지 않게 한다.
SWEEP_AT = 10_000
# 쌓인 양과 상관없이 이 간격으로도 끝난 창을 치운다. 끝난 창의 키가 오래 남지 않게 한다 (처리방침: 2분 안에 지움).
SWEEP_EVERY_SECONDS = 60.0


class MemoryRateCounter:
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._windows: dict[str, tuple[int, float]] = {}  # 키 → (횟수, 창이 끝나는 때)
        self._next_sweep = clock() + SWEEP_EVERY_SECONDS

    async def hit(self, key: str, window_seconds: int) -> tuple[int, int]:
        now = self._clock()
        if now >= self._next_sweep or len(self._windows) >= SWEEP_AT:
            self._windows = {k: v for k, v in self._windows.items() if v[1] > now}
            self._next_sweep = now + SWEEP_EVERY_SECONDS
        count, ends_at = self._windows.get(key, (0, 0.0))
        if ends_at <= now:
            count, ends_at = 0, now + window_seconds
        count += 1
        self._windows[key] = (count, ends_at)
        return count, max(1, round(ends_at - now))

    async def close(self) -> None:
        return None
