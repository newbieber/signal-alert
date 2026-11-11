"""판정 결과를 사람이 읽는 문장(터미널 로그 줄과 알림 본문)으로 바꾼다.

계산은 각 매매법 파일이 하고, 글 틀도 매매법이 선언한다(Indicator.reading, Condition.detail).
여기서는 틀에 숫자를 채우고 종목·날짜·종가 같은 공통 머리말과 꼬리말을 붙이기만 하므로,
매매법이 늘어나도 이 파일은 고치지 않는다.
"""

from signals.domain.checking.market import market_of
from signals.domain.checking.system import ConditionResult, Evaluation, Params, System


def price(value: float, currency: str) -> str:
    if currency == "KRW":
        return f"{value:,.0f}원"
    return f"{value:,.2f} {currency}"


def _foot(result: Evaluation) -> str:
    assert result.session is not None and result.close is not None and result.currency is not None
    return f"일봉 {result.session.isoformat()} 종가 {price(result.close, result.currency)}"


def log_lines(system: System, result: Evaluation) -> list[str]:
    """터미널과 POST /checks 응답에 출력할 줄을 만든다. 첫 줄은 종목·날짜·종가이고, 그 뒤로 지표마다 한 줄씩 붙는다."""
    if result.session is None or result.close is None or result.currency is None:
        return [f"{result.symbol} 끝난 일봉이 없습니다."]
    market_name = "한국" if market_of(result.symbol) == "KR" else "미국"
    lines = [
        f"{result.symbol} {market_name} 일봉 {result.session.isoformat()} 종가 {price(result.close, result.currency)}"
    ]
    first_by_indicator: dict[str, ConditionResult] = {}
    for item in result.conditions:
        first_by_indicator.setdefault(system.condition(item.key).indicator, item)
    for indicator in system.indicators:
        item = first_by_indicator.get(indicator.key)
        if item is None:
            continue
        if item.reason is not None:
            lines.append(f"{indicator.name} 계산 불가 ({item.reason})")
        else:
            lines.append(f"{indicator.name} {indicator.reading.format(**item.values)}")
    return lines


def alert_text(system: System, result: Evaluation, item: ConditionResult, params: Params) -> str:
    """켜진 조건 하나를 알림 본문으로 만든다. 첫 줄은 `[종목] 조건 이름`, 마지막 줄은 일봉 날짜와 종가다."""
    condition = system.condition(item.key)
    fields: dict[str, float] = {**params, **item.values}
    return f"[{result.symbol}] {condition.name}\n{condition.detail.format(**fields)}\n{_foot(result)}"
