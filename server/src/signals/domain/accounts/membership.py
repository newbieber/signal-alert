"""회원 가입 규칙. 근거는 레포의 accounts-privacy.md에 있다.

비밀번호, 사람 이름, 생년월일, 전화번호, 계좌번호는 받지 않는다.
로그인 식별 정보는 계약 이행을 근거로 처리하고, 홍보 안내는 거절할 수 있는 별도 동의로 받는다.
"""

from dataclasses import dataclass
from datetime import datetime

POLICY_VERSION = "2026-12-29"
TERMS_REQUIRED = "이용약관에 동의해야 가입할 수 있습니다."
CONNECTED_PROVIDER = "google"
WEB_REDIRECT = "postmessage"

UNDER_14 = "만 14세 미만은 가입할 수 없습니다."
CHINA_NOTICE = "중국 지역은 처리 고지를 확인하고 별도로 동의해야 가입할 수 있습니다."
PROVIDER_LATER = "아직 연결하지 않은 공급자입니다."
ALREADY_JOINED = "이미 가입한 계정입니다. 로그인으로 들어와 주세요."
NOT_JOINED = "가입한 계정이 없습니다. 회원가입으로 진행해 주세요."
GOOGLE_REJECTED = "구글이 이 로그인을 확인하지 않았습니다."
GOOGLE_CONFIG = "구글 로그인을 쓰려면 GOOGLE_CLIENT_ID와 GOOGLE_CLIENT_SECRET을 .env에 넣습니다."
BAD_REDIRECT = "허용하지 않은 로그인 리다이렉트입니다."
AUTH_REQUIRED = "로그인이 필요합니다."


class AccountError(Exception):
    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


class SignupRejected(AccountError):
    pass


class AccountExists(AccountError):
    pass


class AccountNotFound(AccountError):
    pass


class ProviderNotConnected(AccountError):
    pass


class GoogleNotConfigured(AccountError):
    pass


class AuthRequired(AccountError):
    pass


@dataclass(frozen=True)
class VerifiedIdentity:
    provider: str
    subject: str
    email: str | None


@dataclass(frozen=True)
class Member:
    id: str
    provider: str
    subject: str
    email: str | None
    marketing_opt_in: bool
    processing_suspended: bool
    age_affirmed_at: datetime
    china_notice_at: datetime | None
    policy_version: str
    created_at: datetime
    # 가입할 때 동의한 이용약관의 버전과 그 순간 (ADR-0041). 약관이 생기기 전에 가입한 회원은 비어 있다.
    terms_version: str | None = None
    terms_agreed_at: datetime | None = None


@dataclass(frozen=True)
class AccessRecord:
    action: str
    at: datetime


def alerts_allowed(member: Member) -> bool:
    """처리정지 중인 계정의 정보는 알림에 쓰지 않는다."""
    return not member.processing_suspended


def assert_redirect(redirect_uri: str) -> None:
    if redirect_uri != WEB_REDIRECT:
        raise SignupRejected(BAD_REDIRECT)


def assert_can_signup(
    *,
    provider: str,
    age_affirmed: bool,
    terms_agreed: bool,
    region: str,
    china_notice_accepted: bool,
) -> None:
    if provider != CONNECTED_PROVIDER:
        raise ProviderNotConnected(PROVIDER_LATER)
    if not age_affirmed:
        raise SignupRejected(UNDER_14)
    if not terms_agreed:
        raise SignupRejected(TERMS_REQUIRED)
    if region == "CN" and not china_notice_accepted:
        raise SignupRejected(CHINA_NOTICE)


def assert_can_login(*, provider: str) -> None:
    if provider != CONNECTED_PROVIDER:
        raise ProviderNotConnected(PROVIDER_LATER)
