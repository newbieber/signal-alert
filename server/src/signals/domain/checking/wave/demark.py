"""톰 드마크. TD 시퀀셜.

보는 지표: TD 셋업 카운트, TD 카운트다운, TDST(셋업 구간 극값).
매수 포인트: 셋업 9, 종가가 4일 전 종가보다 낮은 날이 9일 연속이면 반등 임박.
카운트다운 13, 그 뒤 종가가 2일 전 저가 이하인 날을 세어 13이면 매수.
매도: 매도 셋업 9(종가가 4일 전보다 높은 날 9연속).
완전히 기계적이다. 일봉 50개면 된다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("wave", "demark", "톰 드마크")
