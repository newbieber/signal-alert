"""토스증권 일봉을 조회하는 MarketDataSource 구현체. 주문 API는 호출하지 않는다."""

from datetime import datetime

import httpx

from signals.core.clock import NaiveDatetimeError, to_utc
from signals.domain.checking.market import Candle
from signals.services.ports import MarketDataError

TOKEN_URL = "https://openapi.tossinvest.com/oauth2/token"
CANDLE_URL = "https://openapi.tossinvest.com/api/v1/candles"


class TossError(MarketDataError):
    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


def _detail(status: int, body: object) -> str:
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


async def _request(client: httpx.AsyncClient, method: str, url: str, **kwargs) -> dict:
    try:
        response = await client.request(method, url, **kwargs)
    except httpx.HTTPError as error:
        raise TossError(f"토스 연결 실패: {error}") from None
    if response.status_code >= 400:
        try:
            body = response.json()
        except ValueError:
            body = None
        raise TossError(_detail(response.status_code, body), status=response.status_code)
    return response.json()


async def fetch_token(client: httpx.AsyncClient, client_id: str, client_secret: str) -> str:
    payload = await _request(
        client,
        "POST",
        TOKEN_URL,
        data={"grant_type": "client_credentials", "client_id": client_id, "client_secret": client_secret},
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
        try:
            # 시각은 받자마자 UTC로 바꾼다. 거래일은 Candle.session_date가 시장 시간대 기준으로 다시 계산한다.
            timestamp = to_utc(datetime.fromisoformat(row["timestamp"]))
        except NaiveDatetimeError as error:
            raise TossError(f"캔들 시각에 시간대가 없습니다: {row['timestamp']}") from error
        candles.append(
            Candle(
                timestamp=timestamp,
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


async def fetch_daily(client: httpx.AsyncClient, token: str, symbol: str, count: int = 200) -> list[Candle]:
    payload = await _request(
        client,
        "GET",
        CANDLE_URL,
        params={"symbol": symbol, "interval": "1d", "count": str(count), "adjusted": "true"},
        headers={"Authorization": f"Bearer {token}"},
    )
    return parse_candles(payload)


class TossMarketData:
    """토큰은 처음 쓸 때 받아 재사용한다. 401이 오면 토큰을 한 번 새로 받아 다시 호출한다."""

    def __init__(self, client_id: str, client_secret: str, http: httpx.AsyncClient | None = None) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._http = http
        self._token: str | None = None

    async def fetch_daily(self, symbol: str, count: int = 200) -> list[Candle]:
        if self._http is not None:
            return await self._fetch_with(self._http, symbol, count)
        async with httpx.AsyncClient(timeout=20) as client:
            return await self._fetch_with(client, symbol, count)

    async def _current_token(self, client: httpx.AsyncClient) -> str:
        if self._token is None:
            self._token = await fetch_token(client, self._client_id, self._client_secret)
        return self._token

    async def _fetch_with(self, client: httpx.AsyncClient, symbol: str, count: int) -> list[Candle]:
        try:
            return await fetch_daily(client, await self._current_token(client), symbol, count)
        except TossError as error:
            if error.status != 401:
                raise
            self._token = None
            return await fetch_daily(client, await self._current_token(client), symbol, count)
