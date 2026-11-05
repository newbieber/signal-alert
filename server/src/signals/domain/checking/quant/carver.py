"""로버트 카버. EWMAC.

보는 지표: EMA 교차(16·64, 32·128)를 가격 변동성(36일 EWMA 표준편차)으로 나눈 예측값, −20~20으로 제한.
매수 포인트: 예측값이 0 위, 클수록 수량을 늘린다. 변동성 목표(연 10~25%)로 수량을 정한다.
매도: 예측값이 0 아래.
책 *Systematic Trading*과 pysystemtrade 코드. 일봉 150개면 된다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("quant", "carver", "로버트 카버")
