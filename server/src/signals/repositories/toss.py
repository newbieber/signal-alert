"""토스증권 일봉 조회. MarketDataSource 구현이다. 주문 API는 호출하지 않는다."""

import json
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from signals.domain.checking.market import Candle
from signals.repositories.base import MarketDataError

TOKEN_URL = "https://openapi.tossinvest.com/oauth2/token"
CANDLE_URL = "https://openapi.tossinvest.com/api/v1/candles"


class TossError(MarketDataError):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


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
        raise TossError(_detail(error.code, error.read()), status=error.code) from None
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


def fetch_daily(token: str, symbol: str, count: int = 200) -> list[Candle]:
    query = urllib.parse.urlencode(
        {
            "symbol": symbol,
            "interval": "1d",
            "count": str(count),
            "adjusted": "true",
        }
    )
    payload = _request(
        f"{CANDLE_URL}?{query}",
        None,
        {"Authorization": f"Bearer {token}"},
    )
    return parse_candles(payload)


class TossMarketData:
    """토큰은 처음 쓸 때 받고 들고 있는다. 401이 오면 한 번 새로 받아 다시 부른다."""

    def __init__(self, client_id: str, client_secret: str) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._token: str | None = None

    def _current_token(self) -> str:
        if self._token is None:
            self._token = fetch_token(self._client_id, self._client_secret)
        return self._token

    def fetch_daily(self, symbol: str, count: int = 200) -> list[Candle]:
        try:
            return fetch_daily(self._current_token(), symbol, count)
        except TossError as error:
            if error.status != 401:
                raise
            self._token = None
            return fetch_daily(self._current_token(), symbol, count)
