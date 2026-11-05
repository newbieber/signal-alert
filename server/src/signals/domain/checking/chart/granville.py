"""조지프 그랜빌. OBV.

보는 지표: OBV(오른 날 거래량을 더하고 내린 날 뺀 누적값), OBV 20일 이동평균, 200일선.
매수 포인트: OBV가 직전 고점을 넘는데 가격은 아직 직전 고점 아래일 때(OBV 선행).
또는 8법칙, 이동평균이 하락을 멈추고 가격이 위로 교차할 때.
OBV는 일봉 60개, 8법칙을 200일선으로 하면 250개. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("chart", "granville", "조지프 그랜빌")
