"""모든 응답에 보안 헤더를 붙이는 미들웨어 (ADR-0042).

이 서버는 JSON만 준다. 그래서 브라우저가 응답을 문서로 읽거나, 다른 사이트의 틀 안에 넣거나, 엉뚱한 종류로 해석하지
못하게 가장 좁게 막는다. 이미 붙어 있는 헤더는 건드리지 않는다.
"""

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# API 문서 화면(FastAPI가 만드는 Swagger UI)은 밖에서 스크립트와 스타일을 불러온다. 이 경로에는 CSP를 붙이지 않는다.
DOCS_PATHS = frozenset({"/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"})

ALWAYS = {
    # 응답의 종류를 브라우저가 내용을 보고 짐작하지 못하게 한다.
    "X-Content-Type-Options": "nosniff",
    # 이 서버에서 다른 곳으로 갈 때 어디서 왔는지 알리지 않는다.
    "Referrer-Policy": "no-referrer",
    # 다른 사이트가 이 응답을 틀(iframe) 안에 넣지 못하게 한다. 아래 CSP의 frame-ancestors와 같은 뜻이고, 옛 브라우저용이다.
    "X-Frame-Options": "DENY",
}
# JSON만 주므로 아무것도 불러오지 못하게 한다. 응답이 문서로 열리더라도 스크립트가 돌지 않는다.
API_CSP = "default-src 'none'; frame-ancestors 'none'"
# 한 번 HTTPS로 온 브라우저는 1년 동안 HTTPS로만 온다. HTTPS로 서비스할 때만 켠다 (SIGNAL_HSTS).
HSTS = "max-age=31536000; includeSubDomains"


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp, hsts: bool) -> None:
        self._app = app
        self._hsts = hsts

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return
        path = scope["path"]
        # 로그인한 요청의 응답은 그 회원의 정보다. 브라우저나 중간 서버가 저장해 두지 못하게 한다.
        private = any(name == b"authorization" for name, _ in scope["headers"])

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in ALWAYS.items():
                    headers.setdefault(name, value)
                if path not in DOCS_PATHS:
                    headers.setdefault("Content-Security-Policy", API_CSP)
                if self._hsts:
                    headers.setdefault("Strict-Transport-Security", HSTS)
                if private:
                    headers.setdefault("Cache-Control", "no-store")
            await send(message)

        await self._app(scope, receive, send_with_headers)
