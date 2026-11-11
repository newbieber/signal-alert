"""장이 끝난 마지막 거래일을 고른다. 휴장일 달력은 쓰지 않는다."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

SEOUL = ZoneInfo("Asia/Seoul")
NEW_YORK = ZoneInfo("America/New_York")


@dataclass(frozen=True)
class Candle:
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    currency: str

    def session_date(self, market: str) -> date:
        zone = SEOUL if market == "KR" else NEW_YORK
        return self.timestamp.astimezone(zone).date()


def market_of(symbol: str) -> str:
    if symbol.isdigit() and len(symbol) == 6:
        return "KR"
    return "US"


def previous_weekday(day: date) -> date:
    day -= timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def last_completed_session_date(market: str, now: datetime) -> date:
    """한국은 15:30, 미국은 뉴욕 16:00이 지난 평일만 끝난 거래일로 본다."""
    if market == "KR":
        local = now.astimezone(SEOUL)
        close_at = time(15, 30)
    else:
        local = now.astimezone(NEW_YORK)
        close_at = time(16, 0)
    if local.weekday() < 5 and local.time() >= close_at:
        return local.date()
    return previous_weekday(local.date())


def completed_candles(candles: list[Candle], market: str, now: datetime) -> list[Candle]:
    """오래된 순으로 정렬된 목록에서, 끝난 거래일 이후의 봉(장중·시간외)을 뺀다."""
    if not candles:
        return []
    target = last_completed_session_date(market, now)
    ordered = sorted(candles, key=lambda candle: candle.timestamp)
    return [candle for candle in ordered if candle.session_date(market) <= target]


def forming_candle(candles: list[Candle], market: str, now: datetime) -> Candle | None:
    """끝난 거래일보다 날짜가 뒤인 봉을 돌려준다. 이 봉의 종가는 아직 바뀔 수 있다."""
    if not candles:
        return None
    latest = max(candles, key=lambda candle: candle.timestamp)
    target = last_completed_session_date(market, now)
    if latest.session_date(market) > target:
        return latest
    return None
