"""제시 리버모어. 피벗.

보는 지표: 피벗 포인트(직전 스윙 고점), 되돌림 깊이, 신고가.
매수 포인트: 조정 뒤 종가가 피벗을 넘을 때. 되돌림 10% 이내, 돌파 2% 이상이 기본값.
매도: 산 값에서 10% 손실이면 무조건. 추가 매수는 오를 때만, 물타기는 하지 않는다.
일봉 60개면 된다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("structure", "livermore", "제시 리버모어")
