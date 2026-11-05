"""에드워드 소프. 확률 차익.

보는 지표: 채점 결과의 승률 p와 손익비 b, 켈리 비율 f* = p − (1 − p) ÷ b.
매수 포인트: 따로 없다. 다른 매매법이 켜졌을 때 "얼마나"를 준다. 보통 절반 켈리.
소프 본인은 전환사채 양건 차익이라 단일 매수로 옮길 수 없다.
채점 결과 화면에 붙는 공통 계산이다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("quant", "thorp", "에드워드 소프")
