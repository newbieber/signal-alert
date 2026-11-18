"""FastAPI 앱을 만든다. 유스케이스는 services에 맡긴다.

외부 연동 구현체(구글 인증, 시세)는 여기서 한 번 고른다. 테스트에서는 가짜 구현체를 넣는다.
"""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from signals.adapters.db.alert_request_repo import SqlAlchemyAlertRequests
from signals.adapters.db.schema import ensure_schema_current
from signals.adapters.identity.google import GoogleIdentity
from signals.adapters.market_data import build_market_data
from signals.adapters.notify.slack import SlackNotifier
from signals.api.deps import session_dependency
from signals.api.v1.accounts import account_router
from signals.api.v1.schemas import CheckResponse, HealthResponse, LocalSchedule
from signals.core.config import Settings
from signals.core.database import make_engine, make_session_factory
from signals.domain.checking.market import SEOUL
from signals.services.check_service import by_symbol
from signals.services.ports import IdentitySource, MarketDataSource, Notifier
from signals.services.schedule import CHECK_AT, log, next_run, schedule_loop
from signals.tasks import broker, configure, run_daily_check


def create_app(
    settings: Settings,
    identity_source: IdentitySource | None = None,
    market_data: MarketDataSource | None = None,
    notifier: Notifier | None = None,
) -> FastAPI:
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    get_session = session_dependency(session_factory)
    source = identity_source or GoogleIdentity(settings.google_client_id, settings.google_client_secret)
    candles_from = market_data or build_market_data(settings)
    notify_to = notifier or SlackNotifier(settings.slack_webhook_url)
    alert_requests = SqlAlchemyAlertRequests(session_factory)
    lock = asyncio.Lock()

    async def enqueue() -> None:
        kicked = await run_daily_check.kiq()
        result = await kicked.wait_result(timeout=180)
        if result.is_err:
            log(f"확인 실패: {result.error}")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # DB가 최신 마이그레이션까지 적용됐는지 확인만 한다. 다르면 서버를 띄우지 않는다 (fail fast).
        await ensure_schema_current(engine)
        configure(alert_requests, candles_from, notify_to)
        if not broker.is_worker_process:
            await broker.startup()
        stop = asyncio.Event()
        task = asyncio.create_task(schedule_loop(stop, enqueue))
        log(f"HTTP 서버 시작. 매일 {CHECK_AT:%H:%M} 한국시간.")
        try:
            yield
        finally:
            stop.set()
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            if not broker.is_worker_process:
                await broker.shutdown()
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

    @app.post("/checks", response_model=CheckResponse)
    async def check_now() -> CheckResponse:
        if lock.locked():
            raise HTTPException(status_code=409, detail="이미 확인 중입니다.")
        async with lock:
            kicked = await run_daily_check.kiq()
            result = await kicked.wait_result(timeout=180)
        if result.is_err:
            raise HTTPException(status_code=500, detail="확인에 실패했습니다.")
        return CheckResponse(lines=result.return_value)

    return app
