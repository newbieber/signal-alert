"""페리 카우프만. 적응 이동평균(KAMA).

보는 지표: 효율비 ER = |10일 종가 변화| ÷ 10일 변화 절대값 합, KAMA(ER로 2~30일 사이 평활 상수를 바꾸는 EMA).
매수 포인트: 종가가 KAMA를 위로 교차하고 KAMA가 오를 때. 잡음 필터로 KAMA 변화가 최근 20일 변화 표준편차의 0.1배 이상.
매도: 종가가 KAMA 아래.
일봉 40개면 된다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("quant", "kaufman", "페리 카우프만")
