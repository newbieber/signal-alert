"""매일 검사 실행 기록의 규칙 (ADR-0019). 저장은 check_runs 테이블(adapters/db/check_run_repo.py)이 한다.

한 실행은 "이 시장의 이 거래일 검사를 한 번 돌렸다"이다. 같은 시장·거래일은 한 번만 진행한다.
- 처음 시작: 행이 없으면 running으로 넣는다. 이미 있으면 다른 실행이 맡은 것이다.
- 다시 돌리기: failed 행, 그리고 running인데 STALE_AFTER보다 오래된 행(전원이 꺼져 상태를 못 고친 실행)은 넘겨받는다.
- succeeded 행은 다시 돌리지 않는다.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

RUNNING = "running"
SUCCEEDED = "succeeded"
FAILED = "failed"

# 매일 검사는 보통 1~2분에 끝난다. 이보다 오래 running이면 죽은 실행으로 본다.
# 짧게 잡으면 느리지만 살아 있는 실행을 죽은 것으로 보고 두 번 돌린다.
STALE_AFTER = timedelta(minutes=30)


@dataclass(frozen=True)
class ClaimedRun:
    """이 프로세스가 맡은 실행. started_at은 끝낼 때 "아직 내 실행인가"를 확인하는 표시로도 쓴다."""

    id: int
    started_at: datetime
