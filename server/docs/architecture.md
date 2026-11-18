# signal 서버 아키텍처

서버는 계층형 아키텍처(Layered Architecture)로 나누고, 외부 연동은 포트·어댑터(Ports and Adapters)로 분리했다. 처음(ADR-0002)에는 저장소 패턴 이름(`repositories/`)을 썼고, 2026-11-10에 폴더 이름을 포트·어댑터로 바꿨다([ADR-0020](../../docs/adr/0020-adapters-and-ports.md)). 결정 기록은 [ADR-0002](../../docs/adr/0002-server-architecture.md), 폴더 표는 [README](../README.md#폴더)에 있고, 이 문서에는 **그림**과 **이 구조를 고른 이유**만 적는다.

## 1. 계층과 의존 방향

화살표는 "의존한다(import한다)"는 뜻이고, 화살표를 받는 쪽은 보내는 쪽을 모른다.

```mermaid
flowchart TD
    subgraph entry["진입점 · 조립 지점"]
        CLI["cli.py<br/>uv run signal / --once / --sync-stocks / --add-alert"]
        APP["api/app.py<br/>create_app()"]
    end

    subgraph api["api/v1 — HTTP"]
        ROUTER["accounts.py<br/>경로, 상태 코드"]
        SCHEMA["schemas.py<br/>요청·응답 Pydantic"]
    end

    subgraph services["services — 유스케이스"]
        CHECK["check_service.py<br/>알림 요청 읽기 → 판정 → 요청한 조건 중 처음 켜진 것만 알림"]
        MEASURE["measure_service.py<br/>알림 요청 읽기 → 과거 판정 → 표"]
        STOCK["stock_service.py<br/>거래소 목록 받기 → stocks 맞추기 (티커 변경은 isin_code로)"]
        ALERTREQ["alert_request_service.py<br/>알림 요청 넣기·빼기"]
        ACCOUNT["account_service.py<br/>가입·로그인·탈퇴"]
        SCHED["schedule.py<br/>매일 07:10"]
    end

    subgraph shapes["services/ports.py — 포트(Protocol)"]
        P1["AlertRequestSource"]
        P6["StockRepository"]
        P7["AlertRequestRepository"]
        P2["AccountRepository"]
        P3["IdentitySource"]
        P4["MarketDataSource · StockListSource"]
        P5["Notifier"]
    end

    subgraph impl["adapters — 구현체"]
        R1["db/alert_request_repo.py<br/>SQLAlchemy"]
        R7["db/schema.py<br/>DB 버전 확인 (Alembic)"]
        R6["db/stock_repo.py<br/>SQLAlchemy"]
        R2["db/account_repo.py<br/>SQLAlchemy"]
        R3["identity/google.py<br/>httpx"]
        R4["market_data/toss.py (다음 kis.py)<br/>httpx"]
        R5["notify/slack.py · console.py (다음 fcm.py)<br/>httpx"]
    end

    subgraph domain["domain — 순수 파이썬"]
        CHECKING["checking/<br/>Candle, 지표, System·Evaluation, report, measure"]
        ACCOUNTS["accounts/<br/>Member, 가입 규칙, 처리방침"]
        STOCKS["stocks/<br/>ListedStock·StoredStock, 거래소 → 시장"]
    end

    CORE["core — Settings, DB 엔진"]

    CLI --> APP
    CLI --> R1 & R4 & R5 & R6 & R7
    CLI --> ALERTREQ
    ALERTREQ --> P7
    R1 -. 구현 .-> P7
    APP --> ROUTER
    APP --> R1 & R3 & R4 & R5 & R7
    APP --> CHECK & SCHED
    ROUTER --> SCHEMA
    ROUTER --> ACCOUNT
    ROUTER --> R2
    CHECK --> P1 & P4 & P5
    MEASURE --> P1 & P4
    STOCK --> P4 & P6
    CLI --> STOCK
    R6 -. 구현 .-> P6
    MEASURE --> CHECKING
    CLI --> MEASURE
    ACCOUNT --> P2
    CHECK --> CHECKING
    ACCOUNT --> ACCOUNTS
    R1 -. 구현 .-> P1
    R2 -. 구현 .-> P2
    R3 -. 구현 .-> P3
    R4 -. 구현 .-> P4
    R5 -. 구현 .-> P5
    shapes --> domain
    impl --> domain
    impl --> CORE
    services --> CORE
```

그림에서 볼 것은 세 가지다.

- **domain은 어디에도 의존하지 않는다.** FastAPI, SQLAlchemy, httpx를 import하지 않으므로 지표 계산과 가입 규칙을 순수 파이썬만으로 테스트한다.
- **services는 포트에만 의존한다.** `check_service`는 토스나 슬랙 구현체가 아니라 `MarketDataSource`와 `Notifier` 포트를 받는다. 테스트 `test_services_import_only_allowed_modules`가 services의 import를 허용 목록(표준 라이브러리 + `signals.core`·`domain`·`services`)으로 검사한다. 2026-11-10 전에는 금지 목록 방식이어서 `symbol_repo`를 직접 import한 두 곳을 잡지 못했다 (ADR-0020).
- **DB 구조는 그림 밖의 `migrations/`(Alembic)가 바꾼다.** 서버와 CLI는 시작할 때 `db/schema.py`로 버전이 맞는지 확인만 한다 (3번의 세 번째 흐름).
- **어떤 구현체를 쓸지는 조립 지점 두 곳, `create_app`과 `cli`에서만 정한다.** 그래서 시세 출처를 KIS로 바꾸려면 "어댑터 파일 하나 추가 + 조립 지점 한 줄 변경"이면 된다 ([ADR-0001](../../docs/adr/0001-market-data-source.md)).

## 2. 포트와 구현체의 짝

| 포트 (`services/ports.py`) | 하는 일 | 지금 구현체 | 다음 구현체 | 올라오는 예외 |
| --- | --- | --- | --- | --- |
| `AlertRequestSource` | 매일 검사가 볼 알림 요청 (종목·매매법·조건) | `SqlAlchemyAlertRequests` (`alert_requests`) | 회원 칸이 붙은 테이블 (4~6단계) | — |
| `AlertRequestRepository` | 알림 요청 넣기·빼기, commit | `SqlAlchemyAlertRequestRepository` | — | — |
| `StockRepository` | 종목 목록(`stocks`) 맞추기, commit | `SqlAlchemyStockRepository` | — | — |
| `StockListSource` | 거래소별 상장 종목 목록 | `TossMarketData` | `KisMarketData` | `MarketDataError` |
| `AccountRepository` | 회원·세션·접속기록, commit | `SqlAlchemyAccountRepository` | — | `RepositoryConflict` |
| `IdentitySource` | 인증 코드 → 검증된 신원 정보 | `GoogleIdentity` | 애플 | 도메인 `AccountError` |
| `MarketDataSource` | 일봉 | `TossMarketData` | `KisMarketData` | `MarketDataError` |
| `Notifier` | 알림 글 한 건 | `SlackNotifier` | `FcmNotifier` | `NotifyError` |

예외도 포트와 함께 정의한다. 서비스는 "토스가 403을 돌려줬다"는 사실 대신 "시세를 못 받았다"는 것만 알고 다음 종목으로 넘어간다.

## 3. 흐름 세 가지

### 요청 하나: `GET /v1/accounts/me`

```mermaid
sequenceDiagram
    participant App as 앱·웹
    participant API as api/v1/accounts.py
    participant Svc as AccountService
    participant Repo as SqlAlchemyAccountRepository
    participant DB as MySQL

    App->>API: Authorization: Bearer 토큰
    API->>API: 세션 열기 (Depends)
    API->>Svc: authenticate(토큰)
    Svc->>Svc: sha256(토큰)
    Svc->>Repo: member_by_token_hash(해시)
    Repo->>DB: SELECT sessions ⋈ members
    DB-->>Repo: 행
    Repo-->>Svc: Member
    Svc->>Repo: add_log("view") → commit()
    Svc-->>API: Member, 접속기록
    API-->>App: MemberResponse (JSON)
```

### 매일 검사: 07:10 또는 `POST /checks`

```mermaid
sequenceDiagram
    participant Clock as schedule_loop
    participant Task as tasks.run_daily_check
    participant Svc as check_service
    participant Src as MarketDataSource
    participant Dom as domain/checking
    participant Ntf as Notifier

    participant Req as AlertRequestSource

    Clock->>Task: kiq() (지금은 같은 프로세스)
    Task->>Svc: execute_check(alert_requests, source, notifier)
    Svc->>Req: list_requests()
    Req-->>Svc: AlertRequest[] (stocks 전체가 아니라 요청한 종목만, ADR-0022)
    loop 요청이 있는 종목마다 (시세는 종목마다 한 번)
        Svc->>Src: await fetch_daily(symbol)
        Src-->>Svc: Candle[] 또는 MarketDataError
        loop 그 종목에 요청한 매매법마다
        Svc->>Dom: completed_candles → System.check(symbol, candles, 수치)
        Dom->>Dom: evaluate(오늘까지) + evaluate(어제까지)
        Dom-->>Svc: Evaluation (조건별 켜짐·어제 켜짐·값)
        Svc->>Dom: report.log_lines / alert_text (템플릿은 매매법이 선언)
        loop 요청한 조건 중 처음 켜진 것마다 (newly_fired)
            Svc->>Ntf: await send(글)
        end
        end
    end
    Svc-->>Task: 로그 줄 목록
```

2-1단계(ADR-0019)에서 이 흐름은 API 서버 밖으로 나간다: 스케줄러 → `--once` → `check_runs`로 한 번만 시작 → 판정과 `alerts`(outbox)를 한 트랜잭션에 저장 → 릴레이 → Kafka → 소비자가 보낸다. 그때 이 그림을 바꾼다.

`await fetch_daily`로 기다리는 동안 이벤트 루프가 비어 있으므로, 그사이 들어온 HTTP 요청은 그대로 처리된다. 검사 한 번이 종목 열 개를 각각 30초씩 기다려도 `GET /v1/accounts/me`는 느려지지 않는다. 다만 프로세스가 하나뿐이라 CPU를 오래 쓰는 계산이 들어오면 그때는 응답이 늦어진다. Taskiq에 실제 브로커를 붙일지는 이 점을 기준으로 정한다.

### DB 구조 바꾸기: 마이그레이션 → 서버 시작

```mermaid
sequenceDiagram
    participant Dev as 개발자·배포 단계
    participant Alembic as alembic upgrade head
    participant DB as MySQL
    participant Srv as 서버·CLI 시작
    participant Chk as db/schema.py

    Dev->>Alembic: 배포에서 한 번만
    Alembic->>DB: 아직 안 한 migrations/versions/* 차례대로
    Alembic->>DB: alembic_version = head
    Dev->>Srv: 마이그레이션이 성공하면 새 서버
    Srv->>Chk: ensure_schema_current(engine)
    Chk->>DB: SELECT alembic_version
    alt 코드의 head와 같음
        Chk-->>Srv: 통과 → 요청 받기 시작
    else 다르거나 없음
        Chk-->>Srv: SchemaOutOfDate → 시작하지 않음
    end
```

- 서버는 마이그레이션을 **돌리지 않는다.** 여러 대가 동시에 켜지면 같은 마이그레이션이 겹치고, 실패하면 반쯤 바뀐 DB 위에 서버가 뜨기 때문이다. 배포의 한 단계가 한 번만 돌린다 (conventions 12-4).
- 확인만 해 두면, 마이그레이션을 빠뜨린 배포가 "첫 요청 때 `Table doesn't exist`"가 아니라 "시작할 때 실패"로 드러난다.
- DB 주소는 서버와 Alembic이 같은 `.env`의 `SIGNAL_DATABASE_URL`을 읽는다. `alembic.ini`에는 적지 않는다.
- 테스트는 빠르게 돌려고 `create_tables()`(`create_all` + head 표시)를 쓰고, `tests/test_migrations.py`가 `upgrade head` 결과와 테이블 정의가 같은지 따로 확인한다.

## 4. 이 구조를 고른 이유

세 가지 선택지는 ADR-0002의 표에 있다. 2026-11-05에 A(계층형 유지)를 고른 이유는 다섯 가지다. 그 뒤 2026-11-10에 다섯째 이유에 적은 길대로 이름만 B 쪽으로 옮겼다 (ADR-0020).

**첫째, 의존 방향은 이미 맞았다.** 2026-11-05에 코드를 읽어 보니 domain은 프레임워크에 의존하지 않았고, 시세는 `MarketDataSource` 인터페이스 뒤에 있었다. B(Hexagonal)의 핵심은 "안쪽이 포트를 선언하고 바깥쪽 어댑터가 구현한다"인데, 이건 이미 하고 있었다. B로 바꾸면 `repositories/base.py`는 `domain/ports/`로, `repositories/`는 `adapters/`로 이름이 바뀌지만 import 그래프는 그대로다. 이름을 바꾸는 데 드는 시간이 얻는 것보다 컸다. (2026-11-10 재검토: 폴더 이름이 헷갈린다는 질문이 나오고 규칙 위반도 발견되어 이름만 B 쪽으로 바꿨다. `repositories/base.py` → `services/ports.py`, `repositories/` → `adapters/`. import 그래프는 그대로다 — [ADR-0020](../../docs/adr/0020-adapters-and-ports.md).)

**둘째, 다음 단계마다 어느 계층이 바뀌는지 미리 보인다.** plan.md 12번의 순서를 계층에 대 보면 다음과 같다.

| 단계 | 할 일 | 바뀌는 계층 |
| --- | --- | --- |
| 1 | KIS로 바꾸고 일봉 저장 | adapters에 `market_data/kis.py`, `db/candle_repo.py` 추가. services는 `CandleRepository` 포트만 추가 |
| 2 | 매매법 수치 저장 | domain에는 이미 `Parameter` 선언이 있음. adapters에 `db/settings_repo.py`, api에 `/v1/settings` |
| 3 | 즐겨찾기 | adapters에 `db/watchlist_repo.py`, api에 `/v1/watchlist` |
| 4 | 회원별 검사 | services `check_service`만 바뀜. domain `evaluate`는 이미 `overrides`를 받음 |
| 5 | 차트 | api에 `/v1/symbols/{symbol}/chart`. domain `Evaluation`을 날짜마다 돌림 |
| 6 | 푸시 | adapters에 `notify/fcm.py`. services는 `Notifier` 그대로 |

여섯 단계 모두 domain과 services의 인터페이스는 바뀌지 않고, 구현체 파일과 경로만 늘어난다. C(기능별 모듈)는 폴더가 요구사항과 1:1로 맞아 보기 좋지만, 4단계 하나만 해도 candles·settings·watchlist·devices·alerts 다섯 저장소를 모두 읽는다. 유스케이스 하나가 모듈 다섯 개에 걸치면 기능별로 나눈 세로 경계는 문서에만 있는 경계가 된다.

**셋째, 가짜 객체(테스트 더블)를 넣기 쉽다.** `create_app(settings, identity_source=, market_data=, notifier=)`의 인자 세 개로 외부 연동을 모두 갈아 끼울 수 있다. 테스트 가운데 네트워크나 개발 MySQL을 쓰는 테스트는 없다(2026-11-18 기준 124개). DB는 SQLite 메모리나 임시 파일을 쓴다. 토스 401 재발급, 슬랙 500, 구글 토큰 검증 모두 `httpx.MockTransport`나 가짜 클래스로 돌린다. 면접에서 "외부 API를 어떻게 테스트했나"라는 질문에 코드로 답할 수 있다.

**넷째, 첫 버전은 혼자 쓴다.** 이력서에 남는 건 "일봉 5년치 저장, 회원별 조건 검사, 푸시 알림, 테스트 N개" 같은 숫자인데, 폴더 이름을 바꾸는 일은 숫자로 남지 않는다. 그래서 구조는 기능 개발을 막지 않을 만큼만 정하고, 시간은 기능에 쓴다.

**다섯째, 나중에 B나 C로 옮겨 갈 길이 막히지 않는다.** B로 가려면 `base.py`를 `domain/ports.py`로 옮기고 import 경로를 고치면 되고, C로 가려면 `accounts` 관련 파일(domain/accounts, account_repo, account_service, api/v1/accounts)을 한 폴더로 모으면 된다. 파일이 이미 그 단위로 나뉘어 있으니 다시 짤 필요 없이 옮기기만 하면 된다.

## 5. 면접에서 한 문장으로

> "계층형으로 나누고, 외부 연동은 포트·어댑터로 분리했습니다. 도메인은 프레임워크에 의존하지 않고, 서비스는 Protocol로 정의한 포트에만 의존하며, 어떤 구현체를 쓸지는 조립 지점에서만 정합니다. 처음에는 원칙만 Hexagonal과 같게 하고 폴더 이름은 그대로 뒀는데, 이름이 하는 일과 달라 헷갈리고 금지 목록 테스트가 규칙 위반을 놓친 일이 생겨서 폴더 이름을 포트·어댑터로 바꾸고 검사도 허용 목록으로 바꿨습니다. 시세 출처를 토스에서 KIS로 바꿀 때 서비스 코드와 서비스 테스트를 한 줄도 고치지 않고 끝나는지로 이 구조가 맞는지 확인할 계획입니다."

## 6. 아직 정하지 않은 것

ADR-0002 "다시 볼 때"의 두 가지는 정했다. 저장은 개발 DB MySQL([ADR-0017](../../docs/adr/0017-mysql-for-development.md)) + Alembic(2026-11-18), 작업 실행은 배치 분리 + Outbox + Kafka([ADR-0019](../../docs/adr/0019-batch-outbox-kafka.md), 2-1단계에서 만드는 중)다. Taskiq `InMemoryBroker`는 2-1단계에서 걷어 낸다.

남은 것:

- `stocks`를 가리키는 테이블이 늘 때 티커 재사용(폐지된 티커를 다른 회사가 받음)을 어떻게 구분할지 ([ADR-0022](../../docs/adr/0022-stock-list-and-alert-requests.md) "다시 볼 때").
- `daily_candles`의 자연키 `(symbol, session_date)`와 알림 요청의 `stock_id`를 맞출지 (3단계).
