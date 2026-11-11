from datetime import datetime

from signals.domain.checking.market import (
    NEW_YORK,
    SEOUL,
    Candle,
    completed_candles,
    forming_candle,
    last_completed_session_date,
    market_of,
)


def test_symbol_market():
    assert market_of("005930") == "KR"
    assert market_of("SOXL") == "US"


def test_korea_before_close_uses_previous_weekday():
    now = datetime(2026, 10, 22, 10, 50, tzinfo=SEOUL)
    assert last_completed_session_date("KR", now).isoformat() == "2026-10-21"


def test_korea_after_close_uses_today():
    now = datetime(2026, 10, 22, 16, 0, tzinfo=SEOUL)
    assert last_completed_session_date("KR", now).isoformat() == "2026-10-22"


def test_weekend_uses_friday():
    now = datetime(2026, 10, 24, 12, 0, tzinfo=SEOUL)
    assert last_completed_session_date("KR", now).isoformat() == "2026-10-23"


def test_us_after_close_uses_that_new_york_date():
    now = datetime(2026, 10, 21, 16, 30, tzinfo=NEW_YORK)
    assert last_completed_session_date("US", now).isoformat() == "2026-10-21"


def test_forming_us_bar_is_dropped():
    # 2026-10-22 10:50 KST는 뉴욕 기준으로 아직 10-21 밤이라 10-22 봉은 다음 거래일의 장중 봉이다.
    now = datetime(2026, 10, 22, 10, 50, tzinfo=SEOUL)
    older = Candle(
        timestamp=datetime.fromisoformat("2026-10-21T13:00:00+09:00"),
        open=1,
        high=2,
        low=1,
        close=1,
        volume=100,
        currency="USD",
    )
    forming = Candle(
        timestamp=datetime.fromisoformat("2026-10-22T13:00:00+09:00"),
        open=1,
        high=2,
        low=1,
        close=1,
        volume=1,
        currency="USD",
    )
    kept = completed_candles([forming, older], "US", now)
    assert [candle.timestamp for candle in kept] == [older.timestamp]
    assert forming_candle([forming, older], "US", now) == forming
