"""저장소와 바깥 출처. DB와 외부 API에 닿는 코드는 이 층에만 있다.

base.py에 모양(Protocol)과 예외를 둔다. services는 base.py만 import한다.

| 모양               | 구현                                   | 예외               |
| SymbolRepository   | symbol_repo.SqlAlchemySymbolRepository | -                  |
| AccountRepository  | account_repo.SqlAlchemyAccountRepository | RepositoryConflict |
| IdentitySource     | google_identity.GoogleIdentity         | AccountError 계열  |
| MarketDataSource   | toss.TossMarketData (다음 kis.py)      | MarketDataError    |

시세 출처는 market_data.build_market_data가 설정 SIGNAL_MARKET_DATA로 고른다 (ADR-0016).
| Notifier           | slack.SlackNotifier (다음 fcm.py)      | NotifyError        |

tables.py는 SQLAlchemy 테이블이다. 도메인 모델과 분리하고, 구현이 행을 도메인 모델로 바꿔 돌려준다.
바깥 HTTP 호출은 httpx 비동기로 하고, 구현은 http 인자로 클라이언트를 받아 테스트가 가짜를 넣는다.
어느 구현을 쓸지는 api/app.py의 create_app과 cli.py가 고른다.
"""
