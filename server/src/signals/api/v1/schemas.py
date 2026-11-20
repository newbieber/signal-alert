"""HTTP 요청·응답 스키마. 도메인 객체를 그대로 내보내지 않는다."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator

from signals.core.clock import to_utc

# 응답에 담는 순간은 UTC로 내보낸다 (conventions 7번, ADR-0013). 객체를 만들 때 UTC로 바꾸고, 시간대가 없으면 오류를 낸다.
# Pydantic은 UTC datetime을 "2026-11-10T22:10:00Z"처럼 Z를 붙여 직렬화한다.
UtcInstant = Annotated[datetime, AfterValidator(to_utc)]

ProviderName = Literal["google", "apple", "kakao", "naver", "line", "yahoo_japan", "wechat"]


class LocalSchedule(BaseModel):
    """반복되는 현지 시각. UTC로 바꾸지 않고 현지 시각과 IANA 시간대 이름을 함께 보낸다 (conventions 7-1, ADR-0013)."""

    local_time: str = Field(pattern=r"^\d{2}:\d{2}$")
    time_zone: str


class HealthResponse(BaseModel):
    status: str
    symbols: list[str]
    run_at: LocalSchedule
    next_run: UtcInstant


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: ProviderName
    credential: str = Field(min_length=1, max_length=1024)
    redirect_uri: str = Field(min_length=1, max_length=200)
    age_affirmed: bool
    marketing_opt_in: bool = False
    region: str = ""
    china_notice_accepted: bool = False

    @field_validator("region")
    @classmethod
    def region_code(cls, value: str) -> str:
        text = value.strip().upper()
        if text and not (len(text) == 2 and text.isalpha()):
            raise ValueError("지역 코드는 두 글자입니다.")
        return text


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: ProviderName
    credential: str = Field(min_length=1, max_length=1024)
    redirect_uri: str = Field(min_length=1, max_length=200)


class MarketingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    marketing_opt_in: bool


class AccessItem(BaseModel):
    action: str
    at: datetime


class MemberResponse(BaseModel):
    provider: str
    subject: str
    email: str | None
    marketing_opt_in: bool
    processing_suspended: bool
    age_affirmed_at: datetime
    china_notice_at: datetime | None
    policy_version: str
    created_at: datetime
    access: list[AccessItem]


class SessionResponse(BaseModel):
    token: str
    member: MemberResponse


class ChartBar(BaseModel):
    """일봉 하나. 가격은 JSON 숫자이고 통화는 응답의 currency 하나에 둔다 (conventions 7번)."""

    session_date: date  # 그 시장 기준 거래일, YYYY-MM-DD
    open: float
    high: float
    low: float
    close: float
    volume: int


class ChartResponse(BaseModel):
    """차트 한 쪽. candles는 오래된 순. 과거를 더 그리려면 next_before를 before로 넘긴다. 더 없으면 null.

    backfilled가 false면 5년치를 아직 다 채우지 않았다(처음 연 종목). 다음 백필이 채운 뒤 다시 부르면 더 나온다.
    """

    symbol: str
    name: str
    market: Literal["KR", "US"]
    is_listed: bool
    currency: str | None
    candles: list[ChartBar]
    next_before: date | None
    backfilled: bool


class SearchItem(BaseModel):
    """검색 결과 한 줄. 상장 폐지 종목도 같은 순서로 섞여 오고 is_listed로 구분한다 (stock.md 3번).

    내가 담았는지(☆/★)는 즐겨찾기(5단계)에서 붙인다. 조회 수는 순서에만 쓰고 응답에 넣지 않는다 (ADR-0005).
    """

    symbol: str
    name: str
    market: Literal["KR", "US"]
    exchange: str
    is_listed: bool


class SearchResponse(BaseModel):
    results: list[SearchItem]
