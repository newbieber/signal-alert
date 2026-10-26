"""토스증권 일봉 조회. 주문 API는 호출하지 않는다."""

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from hujimoto.domain.checking.market import Candle

TOKEN_URL = "https://openapi.tossinvest.com/oauth2/token"
CANDLE_URL = "https://openapi.tossinvest.com/api/v1/candles"


class TossError(Exception):
    pass


def _detail(status: int, raw: bytes) -> str:
    try:
        body = json.loads(raw.decode())
    except json.JSONDecodeError:
        return f"HTTP {status}"
    if isinstance(body, dict):
        error = body.get("error")
        if isinstance(error, dict):
            code = error.get("code") or error.get("error") or ""
            message = error.get("message") or error.get("error_description") or ""
            return f"HTTP {status} {code} {message}".strip()
        code = body.get("error") or body.get("code") or ""
        message = body.get("error_description") or body.get("message") or ""
        return f"HTTP {status} {code} {message}".strip()
    return f"HTTP {status}"


def _request(url: str, data: bytes | None, headers: dict[str, str]) -> dict:
    request = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as error:
        raise TossError(_detail(error.code, error.read())) from None
    except urllib.error.URLError as error:
        raise TossError(f"토스 연결 실패: {error.reason}") from None


def fetch_token(client_id: str, client_secret: str) -> str:
    form = urllib.parse.urlencode(
        {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
        }
    ).encode()
    payload = _request(
        TOKEN_URL,
        form,
        {"Content-Type": "application/x-www-form-urlencoded"},
    )
    token = payload.get("access_token")
    if not isinstance(token, str) or not token:
        raise TossError("토큰 응답에 access_token이 없습니다.")
    return token


def parse_candles(payload: dict) -> list[Candle]:
    result = payload.get("result")
    rows = result.get("candles") if isinstance(result, dict) else None
    if not isinstance(rows, list):
        raise TossError("캔들 응답 형식이 예상과 다릅니다.")
    candles: list[Candle] = []
    for row in rows:
        candles.append(
            Candle(
                timestamp=datetime.fromisoformat(row["timestamp"]),
                open=float(row["openPrice"]),
                high=float(row["highPrice"]),
                low=float(row["lowPrice"]),
                close=float(row["closePrice"]),
                volume=int(float(row["volume"])),
                currency=str(row["currency"]),
            )
        )
    candles.sort(key=lambda candle: candle.timestamp)
    return candles


def fetch_daily(token: str, symbol: str) -> list[Candle]:
    query = urllib.parse.urlencode(
        {
            "symbol": symbol,
            "interval": "1d",
            "count": "200",
            "adjusted": "true",
        }
    )
    payload = _request(
        f"{CANDLE_URL}?{query}",
        None,
        {"Authorization": f"Bearer {token}"},
    )
    return parse_candles(payload)
