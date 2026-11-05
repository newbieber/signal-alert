"""래리 코너스. RSI(2).

보는 지표: RSI 2일, 200일 단순이동평균, 5일 단순이동평균.
매수 포인트: 종가가 200일선 위이고 RSI(2)가 10 아래일 때. 5 아래면 더 좋다.
매도: 종가가 5일선 위로 마감한 날.
완전히 기계적이다. 일봉 250개가 필요하다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("chart", "connors", "래리 코너스")
