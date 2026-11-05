"""마크 차이킨. 머니플로우.

보는 지표: 누적분산선 A/D(봉 안 종가 위치 × 거래량의 누적), CMF 20 = 20일 머니플로우 합 ÷ 거래량 합, 차이킨 오실레이터 = A/D의 3일 EMA − 10일 EMA.
매수 포인트: CMF가 0 위로 올라오거나, 오실레이터가 0을 위로 교차할 때. 가격은 저점을 낮추는데 A/D는 높이면 더 좋다.
매도: CMF가 0 아래.
일봉 30개면 된다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("chart", "chaikin", "마크 차이킨")
