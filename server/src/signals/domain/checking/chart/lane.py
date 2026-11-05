"""조지 레인. 스토캐스틱.

보는 지표: %K = (종가 − 14일 최저가) ÷ (14일 최고가 − 14일 최저가) × 100, %D = %K의 3일 평균.
매수 포인트: %K가 20 아래에서 %D를 위로 교차할 때. 가격은 저점을 낮추는데 %D는 저점을 높이면(다이버전스) 더 좋다.
매도: %K가 80 위에서 %D를 아래로 교차.
일봉 20개면 된다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("chart", "lane", "조지 레인")
