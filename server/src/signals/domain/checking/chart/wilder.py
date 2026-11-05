"""웰스 와일더. RSI, ATR, DMI.

보는 지표: RSI 14, ATR 14, +DI·−DI·ADX 14, 파라볼릭 SAR.
매수 포인트: +DI가 −DI를 위로 교차하고 ADX > 25일 때. 원전은 교차일 고가를 넘을 때 진입(극점 규칙).
매도: −DI가 +DI 위로 교차하거나 SAR이 가격 위로 넘어올 때.
RSI는 후지모토가 쓰므로 여기서는 DMI를 둔다. 일봉 40개면 된다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("chart", "wilder", "웰스 와일더")
