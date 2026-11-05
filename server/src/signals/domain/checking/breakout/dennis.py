"""리처드 데니스. 터틀.

보는 지표: 20일·55일 최고가, 10일·20일 최저가, N(20일 ATR).
매수 포인트: 종가가 직전 20일 최고가를 넘을 때(시스템 1). 55일이면 시스템 2.
매도: 시스템 1은 10일 최저가, 시스템 2는 20일 최저가. 손절은 산 값 − 2N.
일봉 75개면 된다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("breakout", "dennis", "리처드 데니스")
