"""공지. 운영자가 CLI로 넣고, 앱이 보이는 기간 안의 것만 받아 보여 준다."""

from dataclasses import dataclass
from datetime import datetime

TITLE_MAX = 60
BODY_MAX = 1000
# 한 번에 보여 주는 공지 수. 오래된 공지가 쌓여도 화면이 길어지지 않게 한다.
ACTIVE_LIMIT = 20


class NoticeRejected(ValueError):
    """공지를 넣지 않았을 때 던진다. 메시지는 사람이 읽는 이유다."""


@dataclass(frozen=True)
class Notice:
    id: int
    title: str
    body: str
    starts_at: datetime
    ends_at: datetime | None  # 비어 있으면 지울 때까지 보인다

    def is_active(self, now: datetime) -> bool:
        return self.starts_at <= now and (self.ends_at is None or now < self.ends_at)


def checked_notice(title: str, body: str, now: datetime, ends_at: datetime | None) -> tuple[str, str]:
    """앞뒤 공백을 지운 제목과 본문. 비었거나 너무 길거나 이미 끝난 기간이면 NoticeRejected."""
    title, body = title.strip(), body.strip()
    if not title:
        raise NoticeRejected("제목이 비어 있습니다.")
    if len(title) > TITLE_MAX:
        raise NoticeRejected(f"제목은 {TITLE_MAX}자까지입니다. 지금 {len(title)}자입니다.")
    if not body:
        raise NoticeRejected("본문이 비어 있습니다. --body로 넣어 주세요.")
    if len(body) > BODY_MAX:
        raise NoticeRejected(f"본문은 {BODY_MAX}자까지입니다. 지금 {len(body)}자입니다.")
    if ends_at is not None and ends_at <= now:
        raise NoticeRejected("끝나는 날이 이미 지났습니다.")
    return title, body
