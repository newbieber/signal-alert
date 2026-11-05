"""존 엘러스. 신호 처리 지표.

보는 지표: 피셔 변환(10일 중간값을 −1~1로 정규화해 역쌍곡탄젠트), MESA 적응 이동평균(MAMA·FAMA), 사이버 사이클.
매수 포인트: 피셔 변환이 −1 아래에서 1일 전 값을 위로 교차할 때. 또는 MAMA가 FAMA를 위로 교차할 때.
매도: 반대 교차.
수식과 코드를 모두 공개했다. 일봉 30개면 된다. 규칙은 아직 없다.
"""

from signals.domain.checking.system import pending

SYSTEM = pending("chart", "ehlers", "존 엘러스")
