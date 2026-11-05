"""데이비드 라이언. CAN SLIM 돌파.

보는 지표: 베이스(컵·손잡이)의 피벗 가격, 50일 평균 거래량, 지수 대비 상대강도.
매수 포인트: 종가가 피벗(손잡이 고점)을 넘고 거래량이 50일 평균의 1.4배 이상일 때.
피벗에서 5% 이상 위면 쫓지 않는다.
매도: 산 값에서 7~8% 하락이면 무조건.
이익·매출(C, A)은 재무 자료라 여기 없다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("breakout", "ryan", "데이비드 라이언")
