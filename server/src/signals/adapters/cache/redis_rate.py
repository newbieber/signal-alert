"""요청 횟수를 Redis로 센다 (RateCounter, ADR-0040). 서버가 여러 대여도 한 곳에서 센다.

키마다 INCR로 세고, 처음 셀 때만 만료 시간을 건다(EXPIRE NX). 창이 끝나면 키가 저절로 사라진다.
Redis에 닿지 못하면 RateCounterError만 던진다. 부르는 쪽은 막지 않고 통과시킨다.
"""

from redis.asyncio import Redis
from redis.exceptions import RedisError

from signals.services.ports import RateCounterError


class RedisRateCounter:
    def __init__(self, url: str) -> None:
        # 세는 일 때문에 모든 요청이 늦어지면 안 된다. 닿지 않으면 빨리 포기한다.
        self._redis = Redis.from_url(url, socket_timeout=0.5, socket_connect_timeout=0.5, decode_responses=True)

    async def hit(self, key: str, window_seconds: int) -> tuple[int, int]:
        try:
            async with self._redis.pipeline(transaction=True) as pipe:
                pipe.incr(key)
                pipe.expire(key, window_seconds, nx=True)
                pipe.ttl(key)
                count, _, ttl = await pipe.execute()
        except RedisError as error:
            raise RateCounterError(f"요청 횟수를 세지 못했습니다: {error}") from None
        return int(count), max(1, int(ttl))

    async def close(self) -> None:
        await self._redis.aclose()
