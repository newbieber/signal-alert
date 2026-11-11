"""시각은 UTC로 다룬다. 규칙은 docs/conventions.md 12-3, 이유는 docs/adr/0012-utc-everywhere.md.

들어오는 시각(외부 시스템, API 요청, DB 쓰기)은 모두 to_utc를 거친다. 시간대가 없는 시각은
어느 나라 시각인지 알 수 없으므로 추측하지 않고 예외를 던진다. `astimezone()`은 시간대가 없으면
서버 컴퓨터의 시간대로 가정하기 때문에, 그대로 두면 서버를 옮길 때 값이 조용히 바뀐다.
"""

from datetime import UTC, datetime


class NaiveDatetimeError(ValueError):
    """시간대 정보가 없는 시각을 받으면 던진다."""


def to_utc(value: datetime) -> datetime:
    """시간대가 있는 시각을 UTC로 바꾼다. 시간대가 없으면 NaiveDatetimeError."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise NaiveDatetimeError(f"시간대가 없는 시각입니다: {value.isoformat()}")
    return value.astimezone(UTC)


def now_utc() -> datetime:
    return datetime.now(UTC)
