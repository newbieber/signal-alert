"""앱 버전 HTTP 엔드포인트 (`/v1/app-versions/{platform}`, ADR-0036). 로그인 없이 부른다.

앱이 켜질 때 한 번 부른다. 이 응답이 느리거나 실패해도 앱은 그대로 켜진다(앱 쪽 규칙).
"""

from typing import Literal

from fastapi import APIRouter, HTTPException, Query

from signals.api.v1.schemas import AppVersionResponse
from signals.domain.releases.versions import InvalidVersion, ReleasePolicy, parse_version

Platform = Literal["android", "ios"]


def release_router(policies: dict[str, ReleasePolicy]) -> APIRouter:
    router = APIRouter()

    @router.get("/v1/app-versions/{platform}", response_model=AppVersionResponse)
    async def app_version(
        platform: Platform,
        current: str = Query(..., max_length=32, description="앱의 지금 버전. 1.2.3 또는 1.2.3+45"),
    ) -> AppVersionResponse:
        try:
            version = parse_version(current)
        except InvalidVersion as error:
            raise HTTPException(status_code=422, detail=str(error)) from error
        policy = policies[platform]
        return AppVersionResponse(
            platform=platform,
            update=policy.advise(version).value,
            minimum_version=str(policy.minimum),
            latest_version=str(policy.latest),
            store_url=policy.store_url,
        )

    return router
