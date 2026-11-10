"""시세 출처 고르기. 설정의 SIGNAL_MARKET_DATA 값 하나로 어댑터를 고른다 (ADR-0016).

create_app과 cli는 이 함수만 부른다. 어댑터를 하나 더할 때 고치는 곳은
config.py의 고를 수 있는 값, 이 파일의 분기, 새 어댑터 파일 셋이다.
"""

from signals.adapters.market_data.toss import TossMarketData
from signals.core.config import Settings
from signals.services.ports import MarketDataSource


def build_market_data(settings: Settings) -> MarketDataSource:
    match settings.market_data_source:
        case "toss":
            return TossMarketData(settings.tossinvest_client_id, settings.tossinvest_client_secret)
