"""보낼 알림 한 건 (outbox 행이 될 것, ADR-0019). 검사가 만들고, 저장은 adapters/db/check_run_repo.py,
큐에 넣기는 릴레이가, 슬랙에 보내기는 소비자가 한다.

큐 메시지의 모양도 여기 한 곳에서 정한다. 릴레이(넣는 쪽)와 소비자(읽는 쪽)가 같은 함수를 쓴다.
"""

import json
from dataclasses import dataclass
from enum import StrEnum


@dataclass(frozen=True)
class PendingAlert:
    """처음 켜진 조건 하나에 대한 알림. 같은 (symbol, method, condition, dedupe_key)는 같은 알림이다."""

    symbol: str
    method: str  # System.key
    condition: str  # Condition.key
    dedupe_key: str  # 중복 막기 키. 일봉 매매법은 판정한 거래일(ISO), 실시간 매매법은 봉 시작 시각 등 (ADR-0015 3번)
    text: str


@dataclass(frozen=True)
class OutboxAlert:
    """alerts에 저장된 알림. 릴레이가 집은 것이기도 하고, 소비자가 보내기 직전에 다시 읽은 것이기도 하다."""

    id: int
    symbol: str
    text: str


def encode_alert_message(alert_id: int) -> bytes:
    """큐에 넣을 메시지. 알림 번호만 담는다.

    소비자는 어차피 sent_at을 적으려고 DB를 만지므로, 보내기 직전에 alerts 행을 읽는다(2026-11-19 사용자 결정).
    그래서 문장이 메시지와 DB 두 곳에 나뉘지 않고, 메시지 모양을 바꿀 일도 적다.
    """
    return json.dumps({"alert_id": alert_id}).encode()


def decode_alert_message(raw: bytes | None) -> int | None:
    """메시지에서 알림 번호를 꺼낸다. 모양이 틀리면 None (소비자는 기록만 하고 건너뛴다)."""
    if raw is None:
        return None
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        return None
    alert_id = payload.get("alert_id") if isinstance(payload, dict) else None
    if isinstance(alert_id, bool) or not isinstance(alert_id, int) or alert_id < 1:
        return None
    return alert_id


class Delivery(StrEnum):
    """소비자가 알림 한 건을 처리한 결과."""

    SENT = "sent"  # 이번에 보냈다
    ALREADY_SENT = "already_sent"  # 이미 보낸 알림. 같은 메시지를 다시 읽은 것이다
    MISSING = "missing"  # 그 번호의 알림 행이 없다
