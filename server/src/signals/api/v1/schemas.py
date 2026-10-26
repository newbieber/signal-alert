"""HTTP 요청과 응답. 도메인 객체를 그대로 내보내지 않는다."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ProviderName = Literal["google", "apple", "kakao", "naver", "line", "yahoo_japan", "wechat"]


class HealthResponse(BaseModel):
    status: str
    symbols: list[str]
    run_at: str
    next_run: datetime


class CheckResponse(BaseModel):
    lines: list[str]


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
