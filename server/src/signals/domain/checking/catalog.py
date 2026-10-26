"""매매법 그룹. 판정 함수가 있는 것만 하루에 돈다."""

from dataclasses import dataclass

from hujimoto.domain.checking.breakout.darvas import SYSTEM as darvas
from hujimoto.domain.checking.breakout.dennis import SYSTEM as dennis
from hujimoto.domain.checking.breakout.eckhardt import SYSTEM as eckhardt
from hujimoto.domain.checking.breakout.minervini import SYSTEM as minervini
from hujimoto.domain.checking.breakout.ryan import SYSTEM as ryan
from hujimoto.domain.checking.breakout.williams import SYSTEM as williams
from hujimoto.domain.checking.breakout.zanger import SYSTEM as zanger
from hujimoto.domain.checking.chart.appel import SYSTEM as appel
from hujimoto.domain.checking.chart.bollinger import SYSTEM as bollinger
from hujimoto.domain.checking.chart.elder import SYSTEM as elder
from hujimoto.domain.checking.chart.fujimoto import SYSTEM as fujimoto
from hujimoto.domain.checking.chart.granville import SYSTEM as granville
from hujimoto.domain.checking.chart.kotegawa import SYSTEM as kotegawa
from hujimoto.domain.checking.chart.wilder import SYSTEM as wilder
from hujimoto.domain.checking.macro.druckenmiller import SYSTEM as druckenmiller
from hujimoto.domain.checking.macro.krieger import SYSTEM as krieger
from hujimoto.domain.checking.macro.sperandeo import SYSTEM as sperandeo
from hujimoto.domain.checking.quant.asness import SYSTEM as asness
from hujimoto.domain.checking.quant.baltazar import SYSTEM as baltazar
from hujimoto.domain.checking.quant.shaw import SYSTEM as shaw
from hujimoto.domain.checking.quant.simons import SYSTEM as simons
from hujimoto.domain.checking.quant.thorp import SYSTEM as thorp
from hujimoto.domain.checking.scale.hayashi import SYSTEM as hayashi
from hujimoto.domain.checking.scale.yamazaki import SYSTEM as yamazaki
from hujimoto.domain.checking.structure.livermore import SYSTEM as livermore
from hujimoto.domain.checking.structure.wyckoff import SYSTEM as wyckoff
from hujimoto.domain.checking.system import System
from hujimoto.domain.checking.wave.demark import SYSTEM as demark
from hujimoto.domain.checking.wave.elliott import SYSTEM as elliott
from hujimoto.domain.checking.wave.gann import SYSTEM as gann


@dataclass(frozen=True)
class Group:
    key: str
    title: str
    systems: tuple[System, ...]


GROUPS: tuple[Group, ...] = (
    Group(
        "breakout",
        "변동성 및 추세 돌파",
        (williams, darvas, dennis, eckhardt, minervini, ryan, zanger),
    ),
    Group(
        "chart",
        "차트 지표 및 수급·스캘핑",
        (fujimoto, bollinger, kotegawa, granville, appel, wilder, elder),
    ),
    Group(
        "structure",
        "가격·거래량 구조",
        (wyckoff, livermore),
    ),
    Group(
        "scale",
        "분할 매수",
        (hayashi, yamazaki),
    ),
    Group(
        "quant",
        "퀀트, 수학 및 통계적 차익거래",
        (simons, thorp, asness, shaw, baltazar),
    ),
    Group(
        "wave",
        "파동 및 주기 이론",
        (elliott, gann, demark),
    ),
    Group(
        "macro",
        "글로벌 매크로 및 기술적 모멘텀",
        (druckenmiller, krieger, sperandeo),
    ),
)


def ready_systems() -> tuple[System, ...]:
    return tuple(system for group in GROUPS for system in group.systems if system.check is not None)
