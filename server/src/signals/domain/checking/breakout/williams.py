"""래리 윌리엄스. 변동성 돌파.

보는 지표: 전일 범위(고가 − 저가), 당일 시가.
매수 포인트: 당일 고가가 시가 + k × 전일 범위를 넘을 때. 기본 k는 0.5.
매도: 다음 날 시가. 하루만 든다.
일봉 2개면 된다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("breakout", "williams", "래리 윌리엄스")
