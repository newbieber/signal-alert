"""알림 요청: 어떤 종목을 어떤 매매법으로 검사하고, 그중 어떤 조건이 켜지면 알릴지.

매일 검사는 알림 요청이 있는 종목만 본다. 종목 목록(stocks) 전체를 보지 않는다.
지금은 alert_requests 테이블에 종목과 매매법만 저장하고, 조건은 그 매매법의 모든 조건으로 본다.
회원 × 종목 × 매매법 × 조건 단위의 요청은 plan.md 12번 4~6단계에서 붙인다 (ADR-0022).
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class AlertRequest:
    symbol: str
    method: str  # System.key
    conditions: frozenset[str] | None = None  # 알릴 Condition.key. None이면 그 매매법의 모든 조건

    def wants(self, condition_key: str) -> bool:
        return self.conditions is None or condition_key in self.conditions
