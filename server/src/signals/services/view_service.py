"""종목 상세 조회 수 (ADR-0025). 검색 결과 순서에만 쓰고 화면에 띄우지 않는다 (ADR-0005, stock.md 3번).

- 세기(`record_view`): 같은 사람이 같은 날 같은 종목을 여러 번 열어도 한 번. 회원 ID는 해시로만 넘기고,
  Redis의 하루짜리 SET에만 잠깐 남는다. DB에는 종목별 숫자만 쌓인다.
- 누구인가: 로그인했으면 회원 ID(`viewer_key`), 아니면 앱이 처음 실행될 때 만든 기기 ID(`device_viewer_key`).
  둘 다 없는 요청(직접 호출·봇)은 세지 않는다. 다른 서비스가 하는 방식과 같다(로그인은 회원 ID, 비로그인은 설치 ID로 어림,
  IP는 사람을 가르지 않고 봇 거르기에만).
- 옮기기(`flush_views`): Redis에 쌓인 숫자를 꺼내 `stock_view_days`의 날짜별 줄에 더하고, 30일 지난 줄은 지운다.
  하루 한 번 매일 검사 배치가 부른다.

조회 수는 잃어도 되는 숫자다. Redis가 멈춰도 차트·검색은 그대로 돌고, 세지 못한 것은 로그만 남긴다.
"""

import hashlib
from collections.abc import Callable
from datetime import date, timedelta

from signals.services.ports import StockRepositoryFactory, ViewCounter, ViewCounterError

# 날짜별 조회 수를 얼마나 남기나. 검색은 최근 30일만 보므로 그보다 오래된 줄은 지운다.
KEEP_DAYS = 30


def viewer_key(member_id: str) -> str:
    """회원 ID를 알아볼 수 없게 바꾼 값. 같은 회원이면 늘 같은 값이라 반복 거르기에 쓴다."""
    return hashlib.sha256(f"signal-view:{member_id}".encode()).hexdigest()[:32]


def device_viewer_key(device_id: str) -> str:
    """로그인하지 않은 사람의 기기 ID를 알아볼 수 없게 바꾼 값. 회원 ID 해시와 겹치지 않게 앞말을 다르게 둔다."""
    return hashlib.sha256(f"signal-view-device:{device_id}".encode()).hexdigest()[:32]


async def record_view(
    counter: ViewCounter | None, stock_id: int, viewer: str, day: date, write: Callable[[str], None]
) -> bool:
    if counter is None:
        return False
    try:
        return await counter.record(stock_id, viewer, day)
    except ViewCounterError as error:
        write(str(error))
        return False


async def flush_views(
    counter: ViewCounter, stocks: StockRepositoryFactory, today: date, write: Callable[[str], None]
) -> int:
    """옮긴 조회 수 합계. 꺼낸 뒤 DB 쓰기가 실패하면 그 숫자는 잃는다(잃어도 되는 숫자라 다시 넣지 않는다)."""
    try:
        counts = await counter.take()
    except ViewCounterError as error:
        write(f"{error}. 조회 수는 다음 번에 옮긴다")
        return 0
    async with stocks() as repository:
        await repository.add_views(counts)
        dropped = await repository.drop_views_before(today - timedelta(days=KEEP_DAYS - 1))
        await repository.commit()
    total = sum(counts.values())
    if counts or dropped:
        stocks_counted = len({stock_id for stock_id, _ in counts})
        write(f"조회 수 {stocks_counted}종목 {total}회를 날짜별로 더함, 30일 지난 {dropped}줄 지움")
    return total
