"""한 사람의 매매법. 판정 함수가 있으면 그날 봉으로 켠다."""

from collections.abc import Callable
from dataclasses import dataclass

from hujimoto.domain.checking.market import Candle


@dataclass(frozen=True)
class Alert:
    text: str


Check = Callable[[str, list[Candle]], tuple[list[str], list[Alert]]]


@dataclass(frozen=True)
class System:
    group: str
    key: str
    name: str
    check: Check | None = None


def pending(group: str, key: str, name: str) -> System:
    """규칙은 아직 없다. 폴더에 이름만 둔다."""
    return System(group=group, key=key, name=name)
