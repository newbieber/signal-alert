"""리처드 돈치안. 4주 규칙.

보는 지표: 4주(20일) 최고가·최저가 채널.
매수 포인트: 종가가 직전 20일 최고가를 넘을 때.
매도: 종가가 직전 20일 최저가 아래. 항상 포지션을 가진 도텐 방식이 원전이다.
터틀의 원조다. 일봉 20개면 된다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("breakout", "donchian", "리처드 돈치안")
