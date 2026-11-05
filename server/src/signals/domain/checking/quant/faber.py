"""메브 파버. 10개월 이동평균.

보는 지표: 10개월(약 200일) 단순이동평균.
매수 포인트: 월말 종가가 10개월선 위로 올라올 때.
매도: 월말 종가가 10개월선 아래.
논문 "A Quantitative Approach to Tactical Asset Allocation"(2007). 일봉 250개가 필요하다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("quant", "faber", "메브 파버")
