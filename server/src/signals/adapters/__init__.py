"""어댑터: DB와 외부 API에 닿는 코드는 이 폴더에만 있다 (ADR-0020).

모양(Protocol)과 예외는 services/ports.py에 있다. 여기 구현은 그 모양을 따른다.
services는 adapters를 import하지 않는다. 어느 구현을 쓸지는 api/app.py의 create_app, cli.py, tasks.py가 고른다.

| 모양 (ports.py)    | 구현                                         | 예외               |
| SymbolRepository   | db/symbol_repo.SqlAlchemySymbolRepository    | -                  |
| AccountRepository  | db/account_repo.SqlAlchemyAccountRepository  | RepositoryConflict |
| IdentitySource     | identity/google.GoogleIdentity               | AccountError 계열  |
| MarketDataSource   | market_data/toss.TossMarketData (다음 kis.py) | MarketDataError    |
| Notifier           | notify/slack.SlackNotifier (다음 fcm.py)     | NotifyError        |

시세 출처는 market_data.build_market_data가 설정 SIGNAL_MARKET_DATA로 고른다 (ADR-0016).
db/tables.py는 SQLAlchemy 테이블이다. 도메인 모델과 분리하고, 저장소가 행을 도메인 모델로 바꿔 돌려준다.
바깥 HTTP 호출은 httpx 비동기로 하고, 구현은 http 인자로 클라이언트를 받아 테스트가 가짜를 넣는다.
"""
