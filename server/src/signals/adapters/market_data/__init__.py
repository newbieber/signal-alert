"""시세 출처를 고르는 조립 지점. 설정의 SIGNAL_MARKET_DATA 값 하나로 어댑터를 정한다 (ADR-0016).

create_app과 cli는 이 함수만 부른다. 어댑터를 하나 추가할 때는
config.py의 허용 값, 이 파일의 분기, 새 어댑터 파일 세 곳만 고치면 된다.
"""

from signals.adapters.market_data.toss import TossMarketData
from signals.core.config import Settings
from signals.services.ports import MarketDataSource


def build_market_data(settings: Settings) -> MarketDataSource:
    match settings.market_data_source:
        case "toss":
            return TossMarketData(settings.tossinvest_client_id, settings.tossinvest_client_secret)
