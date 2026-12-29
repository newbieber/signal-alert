"""FastAPI 앱을 만든다. 유스케이스는 services에 맡긴다.

외부 연동 구현체(구글 인증, 시세)는 여기서 한 번 고른다. 테스트에서는 가짜 구현체를 넣는다.
매일 검사는 API 서버에서 돌리지 않는다. 서버 밖 스케줄러가 배치 입구(`signal --once`)를 부른다 (ADR-0019).
서버를 여러 대 띄워도 검사가 여러 번 돌지 않게 하려는 것이다.
"""

import re
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from signals.adapters.cache.memory_rate import MemoryRateCounter
from signals.adapters.cache.redis_rate import RedisRateCounter
from signals.adapters.cache.redis_views import RedisViewCounter
from signals.adapters.db.account_repo import SqlAlchemyAccountRepository
from signals.adapters.db.alert_request_repo import SqlAlchemyAlertRequests
from signals.adapters.db.candle_repo import candle_repositories
from signals.adapters.db.notice_repo import notice_repositories
from signals.adapters.db.schema import ensure_schema_current
from signals.adapters.db.stock_repo import stock_repositories
from signals.adapters.identity.google import GoogleIdentity
from signals.adapters.market_data import build_market_data
from signals.api.deps import member_dependency, session_dependency
from signals.api.rate_limit import RateLimitMiddleware
from signals.api.security_headers import SecurityHeadersMiddleware
from signals.api.v1.accounts import account_router
from signals.api.v1.releases import release_router
from signals.api.v1.schemas import HealthResponse, LocalSchedule
from signals.api.v1.settings import settings_router
from signals.api.v1.stocks import stock_router
from signals.api.v1.support import support_router
from signals.core.config import Settings
from signals.core.database import make_engine, make_session_factory
from signals.domain.accounts.membership import AccountError
from signals.domain.checking.market import SEOUL
from signals.domain.limits.rate import RateRule
from signals.domain.releases.versions import ReleasePolicy, parse_version
from signals.services.account_service import AccountService
from signals.services.check_service import by_symbol
from signals.services.ports import IdentitySource, MarketDataSource, RateCounter, ViewCounter
from signals.services.schedule import CHECK_AT, log, next_run
from signals.services.view_service import device_viewer_key, viewer_key

# 앱이 처음 실행될 때 만드는 기기 ID: 소문자 16진수 32자. 다른 모양은 세지 않는다(아무 값이나 넣어 부풀리기 어렵게).
_DEVICE_ID = re.compile(r"[0-9a-f]{32}")


def create_app(
    settings: Settings,
    identity_source: IdentitySource | None = None,
    market_data: MarketDataSource | None = None,
    views: ViewCounter | None = None,
    rate_counter: RateCounter | None = None,
) -> FastAPI:
    engine = make_engine(settings.database_url)
    session_factory = make_session_factory(engine)
    get_session = session_dependency(session_factory)
    source = identity_source or GoogleIdentity(settings.google_client_id, settings.google_client_secret)
    alert_requests = SqlAlchemyAlertRequests(session_factory)
    # 조회 수 세기 (ADR-0025). 설정에 Redis가 없으면 세지 않는다.
    redis_views = RedisViewCounter(settings.redis_url) if views is None and settings.redis_url else None
    view_counter = views or redis_views
    # 요청 횟수 제한 (ADR-0040). Redis가 있으면 서버 여러 대가 한 곳에서 세고, 없으면 이 프로세스에서 센다.
    rates = rate_counter or (RedisRateCounter(settings.redis_url) if settings.redis_url else MemoryRateCounter())

    async def identify(authorization: str | None, device_id: str | None) -> str | None:
        """로그인했으면 회원 ID 해시, 아니면 기기 ID 해시. 둘 다 없으면 None (ADR-0025)."""
        if authorization and authorization.startswith("Bearer "):
            async with session_factory() as session:
                try:
                    member = await AccountService(SqlAlchemyAccountRepository(session)).authenticate(
                        authorization.removeprefix("Bearer ").strip()
                    )
                    return viewer_key(member.id)
                except AccountError:
                    pass  # 만료된 토큰이면 기기 ID로 센다
        if device_id and _DEVICE_ID.fullmatch(device_id):
            return device_viewer_key(device_id)
        return None

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # DB가 최신 마이그레이션까지 적용됐는지 확인만 한다. 다르면 서버를 띄우지 않는다 (fail fast).
        await ensure_schema_current(engine)
        log("HTTP 서버 시작. 매일 검사는 스케줄러(signal --schedule)가 돌립니다.")
        try:
            yield
        finally:
            if redis_views is not None:
                await redis_views.close()
            await rates.close()
            await engine.dispose()

    app = FastAPI(title="signal", lifespan=lifespan)
    # 나중에 더한 미들웨어가 바깥에 선다. CORS를 바깥에 두어야 429 응답에도 CORS 헤더가 붙어 웹이 이유를 읽는다.
    app.add_middleware(
        RateLimitMiddleware,
        counter=rates,
        rules={"api": RateRule(settings.rate_limit), "auth": RateRule(settings.auth_rate_limit)},
        forwarded_header=settings.client_ip_header,
        write=log,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Authorization"],
    )
    # 가장 바깥에 둔다. 429나 CORS 확인 응답처럼 안쪽에서 바로 끝나는 응답에도 보안 헤더가 붙는다 (ADR-0042).
    app.add_middleware(SecurityHeadersMiddleware, hsts=settings.hsts)
    # 앱 버전 정책 (ADR-0036). 설정의 버전이 틀린 모양이면 여기서 멈춰 서버가 뜨지 않는다 (fail fast).
    app.include_router(
        release_router(
            {
                "android": ReleasePolicy(
                    parse_version(settings.android_min_version),
                    parse_version(settings.android_latest_version),
                    settings.android_store_url,
                ),
                "ios": ReleasePolicy(
                    parse_version(settings.ios_min_version),
                    parse_version(settings.ios_latest_version),
                    settings.ios_store_url,
                ),
            }
        )
    )
    # 공지와 도움말 (ADR-0038). 문의 주소를 따로 정하지 않았으면 처리방침의 연락 주소를 쓴다.
    app.include_router(
        support_router(notice_repositories(session_factory), settings.support_contact or settings.privacy_contact)
    )
    app.include_router(
        account_router(
            get_session,
            source,
            settings.privacy_contact,
            settings.support_contact or settings.privacy_contact,
        )
    )
    # 내 수치 (4단계, ADR-0028). 선언은 로그인 없이, 내 설정은 로그인 필요 (ADR-0026).
    app.include_router(settings_router(get_session, member_dependency(get_session)))
    # 차트는 저장한 일봉을 읽는다. 처음 여는 종목만 토스를 한 번 부른다 (ADR-0023).
    app.include_router(
        stock_router(
            stock_repositories(session_factory),
            candle_repositories(session_factory),
            market_data or build_market_data(settings),
            view_counter,
            identify,
        )
    )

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
