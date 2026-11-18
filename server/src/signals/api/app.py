"""FastAPI 앱을 만든다. 유스케이스는 services에 맡긴다.

외부 연동 구현체(구글 인증)는 여기서 한 번 고른다. 테스트에서는 가짜 구현체를 넣는다.
매일 검사는 API 서버에서 돌리지 않는다. 서버 밖 스케줄러가 배치 입구(`signal --once`)를 부른다 (ADR-0019).
서버를 여러 대 띄워도 검사가 여러 번 돌지 않게 하려는 것이다.
"""

from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from signals.adapters.db.alert_request_repo import SqlAlchemyAlertRequests
from signals.adapters.db.schema import ensure_schema_current
from signals.adapters.identity.google import GoogleIdentity
from signals.api.deps import session_dependency
from signals.api.v1.accounts import account_router
from signals.api.v1.schemas import HealthResponse, LocalSchedule
from signals.core.config import Settings
from signals.core.database import make_engine, make_session_factory
from signals.domain.checking.market import SEOUL
from signals.services.check_service import by_symbol
from signals.services.ports import IdentitySource
from signals.services.schedule import CHECK_AT, log, next_run


def create_app(settings: Settings, identity_source: IdentitySource | None = None) -> FastAPI:
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    get_session = session_dependency(session_factory)
    source = identity_source or GoogleIdentity(settings.google_client_id, settings.google_client_secret)
    alert_requests = SqlAlchemyAlertRequests(session_factory)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # DB가 최신 마이그레이션까지 적용됐는지 확인만 한다. 다르면 서버를 띄우지 않는다 (fail fast).
        await ensure_schema_current(engine)
        log("HTTP 서버 시작. 매일 검사는 스케줄러(signal --schedule)가 돌립니다.")
        try:
            yield
        finally:
            await engine.dispose()

    app = FastAPI(title="signal", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
        ],
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Authorization"],
    )
    app.include_router(account_router(get_session, source, settings.privacy_contact))

    @app.get("/", response_model=HealthResponse)
    async def health() -> HealthResponse:
        symbols = by_symbol(await alert_requests.list_requests())
        upcoming = next_run(CHECK_AT, datetime.now(SEOUL))
        return HealthResponse(
            status="ok",
            symbols=list(symbols),
            run_at=LocalSchedule(local_time=CHECK_AT.strftime("%H:%M"), time_zone=SEOUL.key),
            next_run=upcoming,
        )

    return app
