"""그날 차트에서 켜진 조건만, RSI → MACD → 일목 순서로 고른다."""

from hujimoto.domain.checking.indicators import ichimoku, macd, rsi
from hujimoto.domain.checking.market import Candle, market_of
from hujimoto.domain.checking.system import Alert, System


def _price(value: float, currency: str) -> str:
    if currency == "KRW":
        return f"{value:,.0f}원"
    return f"{value:,.2f} {currency}"


def _num(value: float) -> str:
    return f"{value:.2f}"


def alerts_for(symbol: str, candles: list[Candle]) -> tuple[list[str], list[Alert]]:
    """로그 줄과 슬랙으로 보낼 알림. candles는 끝난 봉만, 오래된 순."""
    if not candles:
        return [f"{symbol} 끝난 일봉이 없습니다."], []
    latest = candles[-1]
    market = market_of(symbol)
    market_name = "한국" if market == "KR" else "미국"
    session = latest.session_date(market)
    lines = [
        f"{symbol} {market_name} 일봉 {session.isoformat()} 종가 {_price(latest.close, latest.currency)}",
    ]
    fired: list[Alert] = []
    header = f"[{symbol}] "

    rsi_value = rsi([candle.close for candle in candles])
    if rsi_value is None:
        lines.append("RSI 계산 불가 (일봉 부족)")
    else:
        lines.append(f"RSI {_num(rsi_value)}")
        if rsi_value <= 30:
            fired.append(Alert(f"{header}RSI 매수\nRSI {_num(rsi_value)} (30 이하)\n일봉 {session.isoformat()} 종가 {_price(latest.close, latest.currency)}"))
        elif rsi_value >= 70:
            fired.append(Alert(f"{header}RSI 매도\nRSI {_num(rsi_value)} (70 이상)\n일봉 {session.isoformat()} 종가 {_price(latest.close, latest.currency)}"))

    macd_value = macd([candle.close for candle in candles])
    if macd_value is None:
        lines.append("MACD 계산 불가 (일봉 부족)")
    else:
        lines.append(
            f"MACD 선 {_num(macd_value.dif)} 시그널 {_num(macd_value.signal)} 어제 선 {_num(macd_value.dif_previous)}"
        )
        detail = (
            f"MACD선 {_num(macd_value.dif)}, 시그널선 {_num(macd_value.signal)}, "
            f"어제 MACD선 {_num(macd_value.dif_previous)}"
        )
        foot = f"일봉 {session.isoformat()} 종가 {_price(latest.close, latest.currency)}"
        if macd_value.buy:
            fired.append(Alert(f"{header}MACD 매수\n{detail}\n선이 시그널 위에 있고 어제보다 높음\n{foot}"))
        elif macd_value.sell:
            fired.append(Alert(f"{header}MACD 매도\n{detail}\n선이 어제보다 낮고 시그널이 선 위에 있음\n{foot}"))

    cloud = ichimoku(
        [candle.high for candle in candles],
        [candle.low for candle in candles],
        [candle.close for candle in candles],
    )
    if cloud is None:
        lines.append("일목 계산 불가 (일봉 부족)")
    else:
        state = "삼역호전" if cloud.buy else "삼역호전 아님"
        lines.append(
            f"일목 전환선 {_num(cloud.tenkan)} 기준선 {_num(cloud.kijun)} "
            f"구름상단 {_num(cloud.cloud_top)} 26일전고가 {_num(cloud.high_26_ago)} → {state}"
        )
        if cloud.buy:
            fired.append(
                Alert(
                    f"{header}일목 매수\n"
                    f"전환선 {_num(cloud.tenkan)} > 기준선 {_num(cloud.kijun)}, "
                    f"종가 {_num(cloud.close)} > 구름상단 {_num(cloud.cloud_top)}, "
                    f"종가 > 26일 전 고가 {_num(cloud.high_26_ago)}\n"
                    f"일봉 {session.isoformat()} 종가 {_price(latest.close, latest.currency)}"
                )
            )
    return lines, fired


SYSTEM = System(group="chart", key="fujimoto", name="후지모토 시게루", check=alerts_for)
