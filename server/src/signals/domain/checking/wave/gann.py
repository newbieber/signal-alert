"""W. D. 갠. 각도, 주기.

보는 지표: 직전 큰 스윙(저점 → 고점)의 50% 되돌림, 1×1 각도선, 90·180·360일 주기.
매수 포인트: 50% 되돌림 자리에서 종가가 전일 고가를 넘어 반등할 때.
매도: 되돌림 62.5% 아래.
각도·주기는 가격 단위에 따라 달라져 설명에만 적는다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("wave", "gann", "W. D. 갠")
