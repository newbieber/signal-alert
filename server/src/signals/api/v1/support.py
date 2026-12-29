"""공지와 도움말 HTTP 엔드포인트 (ADR-0038). 로그인 없이 부른다.

- `GET /v1/notices`: 지금 보이는 공지. 점검이나 장애를 앱을 다시 배포하지 않고 알린다.
- `GET /v1/support`: 자주 묻는 질문과 문의할 곳.
"""

from datetime import UTC, datetime

from fastapi import APIRouter

from signals.api.v1.schemas import FaqItem, NoticeItem, NoticeResponse, SupportResponse
from signals.domain.support.faq import FAQS
from signals.services.ports import NoticeRepositoryFactory
from signals.services.support_service import active_notices


def support_router(notices: NoticeRepositoryFactory, contact: str) -> APIRouter:
    router = APIRouter()

    @router.get("/v1/notices", response_model=NoticeResponse)
    async def list_notices() -> NoticeResponse:
        found = await active_notices(notices, datetime.now(UTC))
        return NoticeResponse(
            notices=[
                NoticeItem(id=n.id, title=n.title, body=n.body, starts_at=n.starts_at, ends_at=n.ends_at) for n in found
            ]
        )

    @router.get("/v1/support", response_model=SupportResponse)
    async def support() -> SupportResponse:
        return SupportResponse(contact=contact, faqs=[FaqItem(question=f.question, answer=f.answer) for f in FAQS])

    return router
