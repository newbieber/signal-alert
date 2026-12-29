"""로그인 세션의 만료 규칙 (ADR-0039). 순수 함수만 둔다.

세션은 두 가지로 끝난다.
- 쓰지 않은 지 오래됐을 때(IDLE). 잃어버리거나 넘긴 기기에 남은 로그인이 저절로 끊긴다.
- 로그인한 지 오래됐을 때(ABSOLUTE). 계속 쓰더라도 언젠가는 다시 로그인해 본인임을 확인한다.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from signals.domain.accounts.membership import Member

# 마지막으로 쓴 뒤 이만큼 지나면 끝난다. 쓸 때마다 다시 센다.
IDLE = timedelta(days=30)
# 로그인한 뒤 이만큼 지나면, 쓰고 있었더라도 끝난다.
ABSOLUTE = timedelta(days=90)
# 마지막으로 쓴 시각은 이 간격으로만 고쳐 적는다. 요청마다 DB에 쓰지 않으려는 것이다.
TOUCH_EVERY = timedelta(hours=1)

SESSION_EXPIRED = "오랫동안 쓰지 않았거나 로그인한 지 오래되어 로그아웃했습니다. 다시 로그인해 주세요."


@dataclass(frozen=True)
class StoredSession:
    member: Member
    created_at: datetime
    last_used_at: datetime | None  # 로그인한 뒤 한 번도 고쳐 적지 않았으면 비어 있다

    @property
    def used_at(self) -> datetime:
        return self.last_used_at or self.created_at


def is_expired(created_at: datetime, used_at: datetime, now: datetime) -> bool:
    """딱 그 시각이 되면 끝난 것으로 본다."""
    return now - created_at >= ABSOLUTE or now - used_at >= IDLE


def needs_touch(used_at: datetime, now: datetime) -> bool:
    return now - used_at >= TOUCH_EVERY
