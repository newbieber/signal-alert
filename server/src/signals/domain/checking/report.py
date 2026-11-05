"""판정 결과를 사람이 읽는 글로 바꾼다. 터미널 로그 줄과 알림 본문.

계산은 각 매매법 파일이 하고, 여기는 숫자를 문장에 넣기만 한다.
"""

from signals.domain.checking.market import market_of
from signals.domain.checking.system import ConditionResult, Evaluation


def price(value: float, currency: str) -> str:
    if currency == "KRW":
        return f"{value:,.0f}원"
    return f"{value:,.2f} {currency}"


def _num(value: float) -> str:
    return f"{value:.2f}"


def _foot(result: Evaluation) -> str:
    assert result.session is not None and result.close is not None and result.currency is not None
    return f"일봉 {result.session.isoformat()} 종가 {price(result.close, result.currency)}"


def log_lines(result: Evaluation) -> list[str]:
    """터미널과 POST /checks 응답에 찍는 줄."""
    if result.session is None or result.close is None or result.currency is None:
        return [f"{result.symbol} 끝난 일봉이 없습니다."]
    market_name = "한국" if market_of(result.symbol) == "KR" else "미국"
    lines = [f"{result.symbol} {market_name} 일봉 {result.session.isoformat()} 종가 {price(result.close, result.currency)}"]
    seen: set[str] = set()
    for item in result.conditions:
        family = item.key.split("_", 1)[0]
        if family in seen:
            continue
        seen.add(family)
        lines.append(_indicator_line(family, item))
    return lines


def _indicator_line(family: str, item: ConditionResult) -> str:
    label = {"rsi": "RSI", "macd": "MACD", "ichimoku": "일목"}[family]
    if item.reason is not None:
        return f"{label} 계산 불가 ({item.reason})"
    v = item.values
    if family == "rsi":
        return f"RSI {_num(v['rsi'])}"
    if family == "macd":
        return f"MACD 선 {_num(v['dif'])} 시그널 {_num(v['signal'])} 어제 선 {_num(v['dif_previous'])}"
    state = "삼역호전" if item.fired else "삼역호전 아님"
    return (
        f"일목 전환선 {_num(v['tenkan'])} 기준선 {_num(v['kijun'])} "
        f"구름상단 {_num(v['cloud_top'])} 26일전고가 {_num(v['high_26_ago'])} → {state}"
    )


def alert_text(result: Evaluation, item: ConditionResult, params: dict[str, float]) -> str:
    """켜진 조건 하나를 알림 본문으로. 첫 줄은 `[종목] 조건 이름`."""
    head = f"[{result.symbol}] "
    foot = _foot(result)
    v = item.values
    if item.key == "rsi_buy":
        return f"{head}RSI 매수\nRSI {_num(v['rsi'])} ({params['rsi_buy']:g} 이하)\n{foot}"
    if item.key == "rsi_sell":
        return f"{head}RSI 매도\nRSI {_num(v['rsi'])} ({params['rsi_sell']:g} 이상)\n{foot}"
    if item.key in ("macd_buy", "macd_sell"):
        detail = f"MACD선 {_num(v['dif'])}, 시그널선 {_num(v['signal'])}, 어제 MACD선 {_num(v['dif_previous'])}"
        if item.key == "macd_buy":
            return f"{head}MACD 매수\n{detail}\n선이 시그널 위에 있고 어제보다 높음\n{foot}"
        return f"{head}MACD 매도\n{detail}\n선이 어제보다 낮고 시그널이 선 위에 있음\n{foot}"
    if item.key == "ichimoku_buy":
        return (
            f"{head}일목 매수\n"
            f"전환선 {_num(v['tenkan'])} > 기준선 {_num(v['kijun'])}, "
            f"종가 {_num(v['close'])} > 구름상단 {_num(v['cloud_top'])}, "
            f"종가 > 26일 전 고가 {_num(v['high_26_ago'])}\n{foot}"
        )
    return f"{head}{item.key}\n{foot}"
