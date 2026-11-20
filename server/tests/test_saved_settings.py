"""열람용 설정 목록 (settings_service.list_saved). 저장한 것은 선언에서 사라져도 빼지 않는다."""

import asyncio
from datetime import UTC, datetime

from signals.domain.checking.settings import StoredSetting
from signals.services.settings_service import list_saved

AT = datetime(2026, 11, 20, tzinfo=UTC)


class FakeRepository:
    def __init__(self, rows: list[tuple[str, StoredSetting]]) -> None:
        self._rows = rows

    async def list_for(self, member_id: str) -> list[tuple[str, StoredSetting]]:
        return self._rows


def test_rows_no_longer_declared_are_still_shown_by_key():
    rows = [
        ("old_method", StoredSetting({"period": 7}, ["old_buy"], AT)),
        ("fujimoto", StoredSetting({"gone_key": 3, "rsi_buy": 25}, ["rsi_buy", "gone_alert"], AT)),
    ]
    saved = asyncio.run(list_saved(FakeRepository(rows), "m"))

    assert [item.scope for item in saved] == ["fujimoto", "old_method"]  # 아는 매매법이 먼저, 모르는 것은 뒤에
    fujimoto, old = saved
    assert [(v.key, v.name, v.text) for v in fujimoto.overrides] == [
        ("gone_key", "gone_key", "3"),
        ("rsi_buy", "RSI 매수, 이 값 이하", "25"),
    ]
    assert [(a.key, a.name) for a in fujimoto.alerts or []] == [("rsi_buy", "RSI 매수"), ("gone_alert", "gone_alert")]
    assert (old.name, old.overrides[0].text, old.alerts[0].name) == ("old_method", "7", "old_buy")
