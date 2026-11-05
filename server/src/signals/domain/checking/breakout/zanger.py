"""댄 쟁거. 차트 패턴과 거래량.

보는 지표: 거래량 배수(당일 ÷ 50일 평균), 패턴의 저항선(직전 고점).
매수 포인트: 저항선을 넘는 날 거래량이 평균의 2~3배 이상일 때.
매도: 돌파한 선 아래로 종가가 돌아오면 바로.
일봉 60개면 된다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("breakout", "zanger", "댄 쟁거")
