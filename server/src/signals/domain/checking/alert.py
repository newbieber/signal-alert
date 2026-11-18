"""보낼 알림 한 건 (outbox 행이 될 것, ADR-0019). 검사가 만들고, 저장은 adapters/db/check_run_repo.py, 보내기는 릴레이가 한다."""

from dataclasses import dataclass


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
    """릴레이가 집은, 아직 보내지 않은 알림."""

    id: int
    symbol: str
    text: str
