"""FastAPI. 유스케이스는 services에 맡긴다.

바깥 출처(구글 인증, 시세)는 여기서 한 번 고른다. 테스트는 가짜를 넣는다.
"""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession

from signals.api.deps import session_dependency
from signals.api.v1.accounts import account_router
from signals.api.v1.schemas import CheckResponse, HealthResponse, LocalSchedule
from signals.core.config import Settings
from signals.core.database import make_engine, make_session_factory
from signals.domain.checking.market import SEOUL
from signals.repositories.base import IdentitySource, MarketDataSource, Notifier
from signals.repositories.google_identity import GoogleIdentity
from signals.repositories.market_data import build_market_data
from signals.repositories.slack import SlackNotifier
from signals.repositories.symbol_repo import SqlAlchemySymbolRepository, prepare_symbols
from signals.services.schedule import log, next_run, schedule_loop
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
    lock = asyncio.Lock()

    async def enqueue() -> None:
        kicked = await run_daily_check.kiq()
        result = await kicked.wait_result(timeout=180)
        if result.is_err:
            log(f"확인 실패: {result.error}")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await prepare_symbols(engine, settings.symbols_file)
        configure(session_factory, candles_from, notify_to)
        if not broker.is_worker_process:
            await broker.startup()
        stop = asyncio.Event()
        task = asyncio.create_task(schedule_loop(settings, stop, enqueue))
        log(f"HTTP 서버 시작. 매일 {settings.run_at:%H:%M} 한국시간.")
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
    async def health(session: AsyncSession = Depends(get_session)) -> HealthResponse:
        symbols = await SqlAlchemySymbolRepository(session).list_codes()
        upcoming = next_run(settings.run_at, datetime.now(SEOUL))
        return HealthResponse(
            status="ok",
            symbols=list(symbols),
            run_at=LocalSchedule(local_time=settings.run_at.strftime("%H:%M"), time_zone=SEOUL.key),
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
