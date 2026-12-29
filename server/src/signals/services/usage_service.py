"""사용 지표 (ADR-0037). 서버에 이미 있는 데이터를 **세기만** 한다. 새로 모으는 것은 없다.

- 사람 하나하나의 행동을 따라가지 않는다. 기간 안의 건수만 센다 (가입 몇 건, 알림 몇 건).
- 결과에 회원 ID, 이메일, 기기 ID가 들어가지 않는다.
- 운영자가 터미널에서 본다(`signal --usage`). 화면이나 API로 내보내지 않는다.
"""

from datetime import datetime, timedelta

from signals.services.ports import UsageCounts, UsageReader

DEFAULT_DAYS = 30
MAX_DAYS = 365


def usage_period(days: int, now: datetime) -> tuple[datetime, datetime]:
    if not 1 <= days <= MAX_DAYS:
        raise ValueError(f"기간은 1일부터 {MAX_DAYS}일까지입니다: {days}")
    return now - timedelta(days=days), now


def _rate(part: int, whole: int) -> str:
    return "—" if whole == 0 else f"{part / whole * 100:.0f}%"


def usage_lines(counts: UsageCounts, days: int) -> list[str]:
    """사람이 읽는 표. 비율은 분모가 0이면 "—"로 적는다."""
    unsent = counts.alerts_fired - counts.alerts_sent
    runs = counts.runs_succeeded + counts.runs_failed
    return [
        f"최근 {days}일",
        f"  가입            {counts.signups}건 (지금 회원 {counts.members_total}명)",
        f"  로그인          {counts.logins}건",
        f"  내 수치 저장    {counts.settings_saved}건 (저장해 둔 회원 {counts.settings_members_total}명, "
        f"회원의 {_rate(counts.settings_members_total, counts.members_total)})",
        f"  종목 상세 조회  {counts.stock_views}건 (종목 {counts.stocks_viewed}개)",
        f"  알림            켜짐 {counts.alerts_fired}건, 보냄 {counts.alerts_sent}건, 아직 못 보냄 {unsent}건",
        f"  매일 검사       성공 {counts.runs_succeeded}번, 실패 {counts.runs_failed}번 "
        f"(성공률 {_rate(counts.runs_succeeded, runs)})",
        f"  검사하는 종목   {counts.alert_stocks_total}개",
    ]


async def usage_report(reader: UsageReader, days: int, now: datetime) -> list[str]:
    since, until = usage_period(days, now)
    return usage_lines(await reader.count(since, until), days)
