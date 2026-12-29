"""요청 횟수 제한의 규칙. 순수 함수만 둔다 (ADR-0040)."""

import hashlib
from dataclasses import dataclass

WINDOW_SECONDS = 60

# 로그인과 가입. 끝없이 시도해 보는 것을 막으려고 훨씬 적게 둔다.
AUTH_PATHS = frozenset({"/v1/accounts/signup", "/v1/accounts/login"})
# 세지 않는 경로. 상태 확인은 감시 도구가 주기적으로 부른다.
EXEMPT_PATHS = frozenset({"/"})


@dataclass(frozen=True)
class RateRule:
    """window_seconds 동안 limit번까지. limit이 0 이하면 제한하지 않는다."""

    limit: int
    window_seconds: int = WINDOW_SECONDS


def group_for(method: str, path: str) -> str | None:
    """이 요청을 어느 묶음으로 셀지. 세지 않으면 None.

    브라우저가 본 요청 전에 보내는 확인 요청(OPTIONS)은 세지 않는다. 세면 웹만 한도가 절반이 된다.
    """
    if method == "OPTIONS" or path in EXEMPT_PATHS:
        return None
    return "auth" if path in AUTH_PATHS else "api"


def client_address(peer: str | None, forwarded: str | None) -> str:
    """요청을 보낸 곳의 주소.

    forwarded는 서버 앞의 프록시가 붙여 준 헤더 값이다(설정으로 켰을 때만 넘어온다). 여러 주소가 쉼표로 이어져 오면
    **맨 뒤**가 우리 프록시가 직접 본 주소다. 앞쪽은 보낸 쪽이 마음대로 적을 수 있어 믿지 않는다.
    """
    if forwarded:
        last = forwarded.split(",")[-1].strip()
        if last:
            return last
    return peer or "unknown"


def counter_key(group: str, address: str) -> str:
    """세는 데 쓰는 키. 주소를 그대로 두지 않고 알아볼 수 없게 바꾼다."""
    digest = hashlib.sha256(f"signal-rate:{address}".encode()).hexdigest()[:32]
    return f"rate:{group}:{digest}"


def is_over(count: int, rule: RateRule) -> bool:
    return rule.limit > 0 and count > rule.limit


def retry_message(seconds: int) -> str:
    return f"요청이 너무 많습니다. {seconds}초 뒤에 다시 시도해 주세요."
