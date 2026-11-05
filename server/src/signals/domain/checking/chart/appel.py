"""제럴드 아펠. MACD.

보는 지표: MACD선(12−26 EMA), 시그널(9 EMA), 히스토그램(선 − 시그널), 0선.
매수 포인트: 히스토그램이 음에서 양으로 바뀌는 날. 0선 아래면 되돌림 매수, 위면 추세 매수.
가격은 저점을 낮추는데 MACD는 저점을 높이면(다이버전스) 더 좋다.
아펠은 매수용 12·26, 매도용 19·39 두 벌을 썼다. 일봉 60개면 된다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("chart", "appel", "제럴드 아펠")
