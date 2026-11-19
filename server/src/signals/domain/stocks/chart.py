"""차트에 그릴 일봉 한 쪽 (ADR-0023). 지표·켜진 날은 4단계(`method`)에서 붙인다."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class DailyBar:
    """저장한 일봉 하나. 가격은 저장한 그대로 Decimal로 들고 있다가 응답을 만들 때 숫자로 바꾼다."""

    session_date: date  # 그 시장 기준 거래일
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int
    currency: str


@dataclass(frozen=True)
class ChartPage:
    """bars는 오래된 순. next_before는 그보다 과거 쪽을 받을 때 넘길 거래일(이 날은 포함하지 않음), 더 없으면 None.

    backfilled가 False면 5년치를 아직 다 채우지 않았다. 다음 백필(`--backfill`)이 채운다.
    """

    bars: list[DailyBar]
    next_before: date | None
    backfilled: bool
