"""토스증권 일봉(MarketDataSource)과 거래소별 종목 목록(StockListSource)을 조회하는 구현체. 주문 API는 호출하지 않는다."""

from collections.abc import Awaitable, Callable
from datetime import datetime

import httpx

from signals.core.clock import NaiveDatetimeError, to_utc
from signals.domain.checking.market import Candle
from signals.domain.stocks.listing import ListedStock
from signals.services.ports import CandlePage, MarketDataError, RateLimited

TOKEN_URL = "https://openapi.tossinvest.com/oauth2/token"
CANDLE_URL = "https://openapi.tossinvest.com/api/v1/candles"
# 거래소별 전체 종목. 페이지 없이 한 번에 준다. 토스 문서는 하루 한 번 받아 저장해 두기를 권한다 (OpenAPI 1.2.28).
STOCKS_ALL_URL = "https://openapi.tossinvest.com/api/v1/stocks/all"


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


def _retry_after(value: str | None) -> float | None:
    """토스는 Retry-After를 초(정수)로 준다 (OpenAPI 1.2.28). 날짜 형식이나 이상한 값이면 None으로 두고 부르는 쪽이 정한다."""
    try:
        seconds = float(value) if value is not None else None
    except ValueError:
        return None
    return seconds if seconds is not None and seconds >= 0 else None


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
        if response.status_code == 429:
            raise RateLimited(_detail(429, body), retry_after=_retry_after(response.headers.get("Retry-After")))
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


def parse_candle_page(payload: dict) -> CandlePage:
    candles = parse_candles(payload)
    raw = payload["result"].get("nextBefore")
    if raw is None:
        return CandlePage(candles, None)
    try:
        next_before = to_utc(datetime.fromisoformat(raw))
    except (TypeError, ValueError, NaiveDatetimeError) as error:
        raise TossError(f"nextBefore 형식이 예상과 다릅니다: {raw!r}") from error
    return CandlePage(candles, next_before)


async def fetch_daily_page(
    client: httpx.AsyncClient, token: str, symbol: str, before: datetime | None, count: int = 200
) -> CandlePage:
    params = {"symbol": symbol, "interval": "1d", "count": str(count), "adjusted": "true"}
    if before is not None:
        # before는 inclusive다. 시각의 + 는 httpx가 %2B로 바꿔 보낸다 (토스 문서가 요구하는 인코딩).
        params["before"] = to_utc(before).isoformat()
    payload = await _request(client, "GET", CANDLE_URL, params=params, headers={"Authorization": f"Bearer {token}"})
    return parse_candle_page(payload)


def parse_listed(payload: dict, exchange: str) -> list[ListedStock]:
    rows = payload.get("result")
    if not isinstance(rows, list):
        raise TossError("종목 목록 응답 형식이 예상과 다릅니다.")
    stocks: list[ListedStock] = []
    for row in rows:
        try:
            stocks.append(
                ListedStock(
                    symbol=str(row["symbol"]),
                    name=str(row["name"]),
                    exchange=exchange,
                    security_type=str(row["securityType"]),
                    is_common_share=bool(row["isCommonShare"]),
                    isin_code=str(row["isinCode"]),
                )
            )
        except (KeyError, TypeError) as error:
            raise TossError(f"종목 목록 한 줄에 필요한 값이 없습니다: {error}") from None
    return stocks


async def fetch_listed(client: httpx.AsyncClient, token: str, exchange: str) -> list[ListedStock]:
    payload = await _request(
        client,
        "GET",
        STOCKS_ALL_URL,
        params={"market": exchange, "status": "ACTIVE"},
        headers={"Authorization": f"Bearer {token}"},
    )
    return parse_listed(payload, exchange)


class TossMarketData:
    """토큰은 처음 쓸 때 받아 재사용한다. 401이 오면 토큰을 한 번 새로 받아 다시 호출한다."""

    def __init__(self, client_id: str, client_secret: str, http: httpx.AsyncClient | None = None) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._http = http
        self._token: str | None = None

    async def fetch_daily(self, symbol: str, count: int = 200) -> list[Candle]:
        return await self._call(lambda client, token: fetch_daily(client, token, symbol, count))

    async def fetch_daily_page(self, symbol: str, before: datetime | None, count: int = 200) -> CandlePage:
        return await self._call(lambda client, token: fetch_daily_page(client, token, symbol, before, count))

    async def fetch_listed(self, exchange: str) -> list[ListedStock]:
        return await self._call(lambda client, token: fetch_listed(client, token, exchange))

    async def _call[T](self, call: Callable[[httpx.AsyncClient, str], Awaitable[T]]) -> T:
        if self._http is not None:
            return await self._with_token(self._http, call)
        async with httpx.AsyncClient(timeout=20) as client:
            return await self._with_token(client, call)

    async def _current_token(self, client: httpx.AsyncClient) -> str:
        if self._token is None:
            self._token = await fetch_token(client, self._client_id, self._client_secret)
        return self._token

    async def _with_token[T](
        self, client: httpx.AsyncClient, call: Callable[[httpx.AsyncClient, str], Awaitable[T]]
    ) -> T:
        try:
            return await call(client, await self._current_token(client))
        except TossError as error:
            if error.status != 401:
                raise
            self._token = None
            return await call(client, await self._current_token(client))
