"""돌아가는 판정은 후지모토다. 나머지 사람은 catalog에 이름만 있다."""

from hujimoto.domain.checking.chart.fujimoto import alerts_for
from hujimoto.domain.checking.system import Alert

__all__ = ["Alert", "alerts_for"]
