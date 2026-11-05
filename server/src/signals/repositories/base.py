"""저장소와 외부 출처가 지켜야 하는 모양. 구현은 SQLAlchemy나 외부 API가 한다.

services는 이 파일의 모양만 안다. 토스, KIS 같은 이름은 구현 파일과 create_app에만 나온다.
"""

from typing import Protocol

from signals.domain.checking.market import Candle


class SymbolRepository(Protocol):
    async def list_codes(self) -> tuple[str, ...]:
        """저장된 종목 코드."""


class MarketDataError(Exception):
    """시세를 받지 못했다. 출처가 무엇이든 이 예외 하나로 올라온다."""


class MarketDataSource(Protocol):
    """일봉을 주는 것. 토큰이나 인증은 구현이 안에서 처리한다."""

    def fetch_daily(self, symbol: str, count: int = 200) -> list[Candle]:
        """오래된 순으로 정렬된 일봉. 마지막 봉은 아직 끝나지 않은 장중 봉일 수 있다.

        실패하면 MarketDataError를 던진다.
        """
