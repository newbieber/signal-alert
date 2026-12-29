"""요청 횟수 제한 미들웨어 (ADR-0040). 한도를 넘으면 429와 Retry-After를 준다.

세는 곳(Redis)에 닿지 못하면 **막지 않고 통과시킨다.** 제한 때문에 서비스 전체가 멈추면 안 된다.
"""

import time
from collections.abc import Callable

from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from signals.domain.limits.rate import RateRule, client_address, counter_key, group_for, is_over, retry_message
from signals.services.ports import RateCounter, RateCounterError

# 세지 못했다는 로그는 이 간격으로 한 번만 남긴다. Redis가 멈춘 동안 요청마다 남기지 않으려는 것이다.
LOG_EVERY_SECONDS = 60.0


class RateLimitMiddleware:
    def __init__(
        self,
        app: ASGIApp,
        counter: RateCounter,
        rules: dict[str, RateRule],
        forwarded_header: str,
        write: Callable[[str], None],
    ) -> None:
        self._app = app
        self._counter = counter
        self._rules = rules
        self._forwarded = forwarded_header.lower().encode()
        self._write = write
        self._last_logged = float("-inf")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        group = group_for(scope["method"], scope["path"])
        rule = self._rules.get(group) if group else None
        if group is None or rule is None or rule.limit <= 0:
            await self._app(scope, receive, send)
            return
        forwarded = None
        if self._forwarded:
            forwarded = next((v.decode("latin-1") for k, v in scope["headers"] if k == self._forwarded), None)
        peer = scope["client"][0] if scope.get("client") else None
        try:
            count, retry_after = await self._counter.hit(
                counter_key(group, client_address(peer, forwarded)), rule.window_seconds
            )
        except RateCounterError as error:
            now = time.monotonic()
            if now - self._last_logged >= LOG_EVERY_SECONDS:
                self._last_logged = now
                self._write(f"{error} 제한 없이 통과시킵니다.")
            await self._app(scope, receive, send)
            return
        if is_over(count, rule):
            response = JSONResponse(
                {"detail": retry_message(retry_after)}, status_code=429, headers={"Retry-After": str(retry_after)}
            )
            await response(scope, receive, send)
            return
        await self._app(scope, receive, send)
