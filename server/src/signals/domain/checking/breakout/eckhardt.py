"""윌리엄 에크하르트. 터틀의 자금 관리.

보는 지표: N(20일 ATR), 1단위 = 계좌의 1% ÷ N.
매수 포인트: 데니스와 같다. 에크하르트의 몫은 수량이다.
½N 오를 때마다 1단위 추가, 최대 4단위. 손절은 산 값 − 2N.
추가 매수는 분할 채점이 생긴 뒤에 한다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("breakout", "eckhardt", "윌리엄 에크하르트")
