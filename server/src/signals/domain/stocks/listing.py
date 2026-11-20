"""거래소에서 받은 상장 종목 한 줄, 저장해 둔 종목 한 줄, 거래소 → 시장(KR·US) 대응표."""

from dataclasses import dataclass

# 목록을 받는 거래소와 그 시장. 순서대로 받는다. KR_ETC·US_ETC는 토스가 나눈 "기타" 묶음이다.
EXCHANGES: dict[str, str] = {
    "KOSPI": "KR",
    "KOSDAQ": "KR",
    "KR_ETC": "KR",
    "NYSE": "US",
    "NASDAQ": "US",
    "AMEX": "US",
    "US_ETC": "US",
}


@dataclass(frozen=True)
class ListedStock:
    """거래소 목록에 오늘 올라 있는 종목 하나. 시세 출처가 무엇이든 이 모양으로 받는다."""

    symbol: str
    name: str
    exchange: str
    security_type: str
    is_common_share: bool
    isin_code: str

    @property
    def market(self) -> str:
        return EXCHANGES[self.exchange]


@dataclass(frozen=True)
class StoredStock:
    """종목 목록(stocks)에 저장해 둔 종목 하나. 다른 테이블은 symbol이 아니라 id로 가리킨다."""

    id: int
    symbol: str
    name: str
    is_listed: bool


@dataclass(frozen=True)
class FoundStock:
    """검색 결과 한 줄 (stock.md 3번). 상장 폐지 종목도 같은 순서로 섞여 나온다."""

    symbol: str
    name: str
    market: str  # KR · US
    exchange: str
    is_listed: bool
