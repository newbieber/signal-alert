"""어댑터 계층. DB와 외부 API를 호출하는 코드는 이 폴더에만 둔다 (ADR-0020).

포트(Protocol)와 예외는 services/ports.py에 있고, 여기 있는 어댑터가 그 포트를 구현한다.
services는 adapters를 import하지 않는다. 어떤 구현체를 쓸지는 조립 지점인 api/app.py의 create_app, cli.py, tasks.py가 정한다.

| 포트 (ports.py)    | 구현체                                       | 예외               |
| AlertRequestSource | db/alert_request_repo.SqlAlchemyAlertRequests | -                  |
| AlertRequestRepository | db/alert_request_repo.SqlAlchemyAlertRequestRepository | -      |
| StockRepository    | db/stock_repo.SqlAlchemyStockRepository      | -                  |
| StockListSource    | market_data/toss.TossMarketData              | MarketDataError    |
| AccountRepository  | db/account_repo.SqlAlchemyAccountRepository  | RepositoryConflict |
| IdentitySource     | identity/google.GoogleIdentity               | AccountError 계열  |
| MarketDataSource   | market_data/toss.TossMarketData (다음 kis.py) | MarketDataError    |
| Notifier           | notify/slack.SlackNotifier (다음 fcm.py)     | NotifyError        |

시세 출처는 market_data.build_market_data가 설정 SIGNAL_MARKET_DATA로 고른다 (ADR-0016).
db/tables.py에는 SQLAlchemy 테이블을 도메인 모델과 분리해 두고, 저장소가 행을 도메인 모델로 바꿔 돌려준다.
외부 HTTP 호출은 httpx 비동기로 한다. 어댑터는 http 인자로 클라이언트를 받으므로 테스트에서 가짜 클라이언트를 넣을 수 있다.
"""
