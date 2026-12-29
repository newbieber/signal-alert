"""HTTP 요청·응답 스키마. 도메인 객체를 그대로 내보내지 않는다."""

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
    field_validator,
)

from signals.core.clock import to_utc

# 응답에 담는 순간은 UTC로 내보낸다 (conventions 7번, ADR-0013). 객체를 만들 때 UTC로 바꾸고, 시간대가 없으면 오류를 낸다.
# Pydantic은 UTC datetime을 "2026-11-10T22:10:00Z"처럼 Z를 붙여 직렬화한다.
UtcInstant = Annotated[datetime, AfterValidator(to_utc)]
# bool이 정수로, "9"가 숫자로 바뀌지 않게 엄격한 타입으로 받는다. 종류 확인은 서버의 check_overrides가 한다.
SettingValue = StrictBool | StrictInt | StrictFloat | StrictStr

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


class AppVersionResponse(BaseModel):
    """앱이 켜질 때 받는 업데이트 판정 (ADR-0036). 앱은 update 값만 따르고 버전을 직접 비교하지 않는다."""

    platform: Literal["android", "ios"]
    update: Literal["required", "recommended", "none"]
    minimum_version: str
    latest_version: str
    store_url: str  # 비어 있으면 앱은 [업데이트] 버튼 없이 안내만 보인다


class NoticeItem(BaseModel):
    id: int
    title: str
    body: str
    starts_at: UtcInstant
    ends_at: UtcInstant | None  # 비어 있으면 끝나는 날이 정해지지 않은 공지다


class NoticeResponse(BaseModel):
    notices: list[NoticeItem]


class FaqItem(BaseModel):
    question: str
    answer: str


class SupportResponse(BaseModel):
    """자주 묻는 질문과 문의할 곳 (ADR-0038)."""

    contact: str  # 문의 메일 주소. 비어 있으면 앱은 [문의하기]를 보이지 않는다
    faqs: list[FaqItem]


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: ProviderName
    credential: str = Field(min_length=1, max_length=1024)
    redirect_uri: str = Field(min_length=1, max_length=200)
    age_affirmed: bool
    terms_agreed: bool  # 이용약관 동의 (ADR-0041). false면 가입을 받지 않는다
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


class SavedValueItem(BaseModel):
    key: str
    name: str
    value: SettingValue
    text: str  # 화면에 그대로 보일 값


class SavedAlertItem(BaseModel):
    key: str
    name: str


class SavedSettingItem(BaseModel):
    """열람에 보이는 설정 한 묶음. 저장한 그대로이고 기본값은 넣지 않는다."""

    scope: str
    name: str
    overrides: list[SavedValueItem]
    has_conditions: bool  # 알림 받을 조건이 있는 범위인가 (account는 없다)
    alerts: list[SavedAlertItem] | None  # null이면 모든 조건
    updated_at: UtcInstant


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
    terms_version: str | None  # 약관이 생기기 전에 가입했으면 비어 있다
    terms_agreed_at: datetime | None
    access: list[AccessItem]
    settings: list[SavedSettingItem]  # 내 수치 (ADR-0028). 바꾼 값만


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


class ChoiceItem(BaseModel):
    value: str
    label: str


class ParameterItem(BaseModel):
    """바꿀 수 있는 수치 하나의 선언 (ADR-0028). 화면은 이것만 보고 입력 칸을 그린다.

    kind: integer·number·ratio(0.08 = 8%)·choice·toggle. 비율도 소수로 주고받는다 (conventions 7번).
    """

    key: str
    name: str
    kind: Literal["integer", "number", "ratio", "choice", "toggle"]
    unit: str
    default: bool | int | float | str
    minimum: float | None
    maximum: float | None
    choices: list[ChoiceItem]


class RuleItem(BaseModel):
    """smaller 수치가 larger 수치보다 작아야 한다."""

    smaller: str
    larger: str


class ConditionItem(BaseModel):
    key: str
    side: Literal["buy", "sell"]
    name: str


class ScopeItem(BaseModel):
    """설정 한 묶음: 대표 매매법 하나 또는 회원 값(account)."""

    key: str
    name: str
    parameters: list[ParameterItem]
    rules: list[RuleItem]
    conditions: list[ConditionItem]


class MethodsResponse(BaseModel):
    scopes: list[ScopeItem]


class SettingRequest(BaseModel):
    """바꾼 값만 보낸다. 기본값과 같은 값은 서버가 빼고 저장한다. alerts가 null이면 모든 조건을 알린다."""

    model_config = ConfigDict(extra="forbid")

    overrides: dict[str, SettingValue] = Field(default_factory=dict, max_length=100)
    alerts: list[str] | None = Field(default=None, max_length=100)


class SettingResponse(BaseModel):
    scope: str
    values: dict[str, SettingValue]  # 기본값 위에 바꾼 값을 덮은 최종 수치
    overrides: dict[str, SettingValue]  # 바꾼 값만
    alerts: list[str] | None
    updated_at: UtcInstant | None
