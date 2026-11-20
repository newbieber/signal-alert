"""종목 상세 조회 수를 Redis로 센다 (ViewCounter, ADR-0025).

- `views:seen:{UTC 날짜}:{stock_id}`: 그날 본 사람(해시)의 SET. 이틀 뒤 저절로 사라진다(TTL).
  SADD가 1을 돌려줄 때만 세므로 같은 사람의 반복은 하루 한 번으로 친다.
- `views:count:{UTC 날짜}:{stock_id}`: 아직 DB에 옮기지 않은 숫자. INCR은 한 줄씩 처리돼 몰려도 잠금 경쟁이 없다.
  날짜를 키에 넣어, 옮기기가 하루 늦어도 센 날짜 그대로 DB의 날짜별 줄에 더한다.
- 옮길 때는 GETDEL로 읽으면서 지운다. 읽고 나서 지우면 그 사이에 들어온 조회가 사라진다.

숫자는 검색 순서에만 쓰여 잃어도 된다. Redis에 닿지 못하면 ViewCounterError만 던지고, 부르는 쪽은 로그만 남긴다.
"""

from datetime import date, timedelta

from redis.asyncio import Redis
from redis.exceptions import RedisError

from signals.services.ports import ViewCounterError

SEEN_TTL = timedelta(days=2)
COUNT_PREFIX = "views:count:"


class RedisViewCounter:
    def __init__(self, url: str) -> None:
        # 조회 수 때문에 차트 응답이 늦어지면 안 된다. 닿지 않으면 빨리 포기한다.
        self._redis = Redis.from_url(url, socket_timeout=0.5, socket_connect_timeout=0.5, decode_responses=True)

    async def record(self, stock_id: int, viewer: str, day: date) -> bool:
        seen = f"views:seen:{day.isoformat()}:{stock_id}"
        try:
            if not await self._redis.sadd(seen, viewer):
                return False
            async with self._redis.pipeline(transaction=False) as pipe:
                pipe.expire(seen, SEEN_TTL)
                pipe.incr(f"{COUNT_PREFIX}{day.isoformat()}:{stock_id}")
                await pipe.execute()
        except RedisError as error:
            raise ViewCounterError(f"조회 수를 세지 못했습니다: {error}") from None
        return True

    async def take(self) -> dict[tuple[int, date], int]:
        counts: dict[tuple[int, date], int] = {}
        try:
            async for key in self._redis.scan_iter(match=f"{COUNT_PREFIX}*", count=500):
                value = await self._redis.getdel(key)
                if value:
                    day, stock_id = key.removeprefix(COUNT_PREFIX).split(":")
                    counts[(int(stock_id), date.fromisoformat(day))] = int(value)
        except RedisError as error:
            raise ViewCounterError(f"조회 수를 꺼내지 못했습니다: {error}") from None
        return counts

    async def close(self) -> None:
        await self._redis.aclose()
