# signal 서버 아키텍처

계층형(Layered Architecture)에 저장소 패턴(Repository)을 더한 구조다. 결정 기록은 [ADR-0002](../../docs/adr/0002-server-architecture.md), 폴더 표는 [README](../README.md#폴더)에 있다. 이 문서는 **그림**과 **이 구조를 고른 이유**만 적는다.

## 1. 층과 의존 방향

화살표는 "안다, import한다"는 뜻이다. 화살표를 받는 쪽은 주는 쪽을 모른다.

```mermaid
flowchart TD
    subgraph entry["진입점 · 조립"]
        CLI["cli.py<br/>uv run signal / --once [--no-notify]"]
        APP["api/app.py<br/>create_app()"]
    end

    subgraph api["api/v1 — HTTP"]
        ROUTER["accounts.py<br/>경로, 상태 코드"]
        SCHEMA["schemas.py<br/>요청·응답 Pydantic"]
    end

    subgraph services["services — 유스케이스"]
        CHECK["check_service.py<br/>종목 읽기 → 판정 → 처음 켜진 것만 알림"]
        MEASURE["measure_service.py<br/>종목 읽기 → 과거 판정 → 표"]
        ACCOUNT["account_service.py<br/>가입·로그인·탈퇴"]
        SCHED["schedule.py<br/>매일 07:10"]
    end

    subgraph shapes["services/ports.py — 모양(Protocol)"]
        P1["SymbolRepository"]
        P2["AccountRepository"]
        P3["IdentitySource"]
        P4["MarketDataSource"]
        P5["Notifier"]
    end

    subgraph impl["adapters — 구현"]
        R1["db/symbol_repo.py<br/>SQLAlchemy"]
        R2["db/account_repo.py<br/>SQLAlchemy"]
        R3["identity/google.py<br/>httpx"]
        R4["market_data/toss.py (다음 kis.py)<br/>httpx"]
        R5["notify/slack.py · console.py (다음 fcm.py)<br/>httpx"]
    end

    subgraph domain["domain — 순수 파이썬"]
        CHECKING["checking/<br/>Candle, 지표, System·Evaluation, report, measure"]
        ACCOUNTS["accounts/<br/>Member, 가입 규칙, 처리방침"]
    end

    CORE["core — Settings, DB 엔진"]

    CLI --> APP
    CLI --> R4 & R5
    APP --> ROUTER
    APP --> R3 & R4 & R5
    APP --> CHECK & SCHED
    ROUTER --> SCHEMA
    ROUTER --> ACCOUNT
    ROUTER --> R2
    CHECK --> P4 & P5
    MEASURE --> P4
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

읽는 법 세 가지.

- **domain은 아무것도 모른다.** FastAPI, SQLAlchemy, httpx를 import하지 않는다. 지표 계산과 가입 규칙은 파이썬만으로 테스트한다.
- **services는 모양만 안다.** `check_service`는 `MarketDataSource`와 `Notifier`를 받지, 토스나 슬랙을 받지 않는다. 테스트 `test_services_import_only_allowed_modules`가 import를 허용 목록(표준 라이브러리 + `signals.core`·`domain`·`services`)으로 검사한다. 2026-11-10 전에는 금지 목록이라 `symbol_repo` 직접 import 두 곳을 놓쳤다 (ADR-0020).
- **어느 구현을 쓸지는 두 곳에서만 고른다.** `create_app`과 `cli`. 그래서 시세 출처를 KIS로 바꾸는 일은 "구현 파일 하나 추가 + 고르는 줄 한 곳 변경"이다 ([ADR-0001](../../docs/adr/0001-market-data-source.md)).

## 2. 모양과 구현의 짝

| 모양 (`base.py`) | 하는 일 | 지금 구현 | 다음 구현 | 올라오는 예외 |
| --- | --- | --- | --- | --- |
| `SymbolRepository` | 종목 코드 목록 | `SqlAlchemySymbolRepository` | — | — |
| `AccountRepository` | 회원·세션·접속기록, commit | `SqlAlchemyAccountRepository` | — | `RepositoryConflict` |
| `IdentitySource` | 인증 코드 → 확인된 식별 | `GoogleIdentity` | 애플 | 도메인 `AccountError` |
| `MarketDataSource` | 일봉 | `TossMarketData` | `KisMarketData` | `MarketDataError` |
| `Notifier` | 글 한 통 | `SlackNotifier` | `FcmNotifier` | `NotifyError` |

예외도 모양에 속한다. 서비스는 "토스가 403을 줬다"가 아니라 "시세를 못 받았다"만 알고 다음 종목으로 넘어간다.

## 3. 흐름 두 가지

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

    Clock->>Task: kiq() (지금은 같은 프로세스)
    Task->>Svc: execute_check(session_factory, source, notifier)
    Svc->>Svc: 종목 목록 읽기
    loop 종목마다
        Svc->>Src: await fetch_daily(symbol)
        Src-->>Svc: Candle[] 또는 MarketDataError
        loop 판정 규칙이 있는 매매법마다 (catalog.ready_systems)
        Svc->>Dom: completed_candles → System.check(symbol, candles, 수치)
        Dom->>Dom: evaluate(오늘까지) + evaluate(어제까지)
        Dom-->>Svc: Evaluation (조건별 켜짐·어제 켜짐·값)
        Svc->>Dom: report.log_lines / alert_text (틀은 매매법이 선언)
        loop 처음 켜진 조건마다 (newly_fired)
            Svc->>Ntf: await send(글)
        end
        end
    end
    Svc-->>Task: 로그 줄 목록
```

`await fetch_daily` 사이에 이벤트 루프가 비므로 그 사이 들어온 HTTP 요청은 처리된다. 검사 하나가 종목 열 개에서 각 30초 걸려도 `GET /v1/accounts/me`는 늦어지지 않는다. 단, 한 프로세스라서 CPU를 오래 쓰는 계산이 들어오면 그때는 늦어진다. 이것이 Taskiq에 실제 브로커를 붙일지 정할 때 볼 기준이다.

## 4. 이 구조를 고른 이유

세 선택지는 ADR-0002의 표에 있다. A(계층형 유지)를 고른 이유는 다섯이다.

**첫째, 방향이 이미 맞았다.** 2026-11-05 코드를 읽었을 때 domain은 프레임워크를 몰랐고 시세는 `MarketDataSource` 뒤에 있었다. B(Hexagonal)의 핵심은 "안쪽이 모양을 선언하고 바깥이 구현한다"인데, 그 핵심은 이미 하고 있었다. B로 바꾸면 `repositories/base.py`가 `domain/ports/`로, `repositories/`가 `adapters/`로 이름이 바뀌지만 import 그래프는 같다. 이름을 바꾸는 데 드는 시간이 얻는 것보다 컸다. (2026-11-10 다시 봄: 폴더 이름이 헷갈린다는 질문과 규칙 위반이 나와, 이름만 B 쪽으로 바꿨다. `repositories/base.py` → `services/ports.py`, `repositories/` → `adapters/`. import 그래프는 그대로다 — [ADR-0020](../../docs/adr/0020-adapters-and-ports.md).)

**둘째, 다음 단계에서 어느 층이 바뀌는지 미리 보인다.** plan.md 12번 순서를 층에 대보면 이렇다.

| 단계 | 할 일 | 바뀌는 층 |
| --- | --- | --- |
| 1 | KIS로 바꾸고 일봉 저장 | adapters에 `market_data/kis.py`, `db/candle_repo.py` 추가. services는 `CandleRepository` 모양만 추가 |
| 2 | 매매법 수치 저장 | domain은 이미 `Parameter` 선언. adapters에 `db/settings_repo.py`, api에 `/v1/settings` |
| 3 | 즐겨찾기 | adapters에 `db/watchlist_repo.py`, api에 `/v1/watchlist` |
| 4 | 회원별 검사 | services `check_service`만 바뀜. domain `evaluate`는 이미 `overrides`를 받음 |
| 5 | 차트 | api에 `/v1/symbols/{symbol}/chart`. domain `Evaluation`을 날짜마다 돌림 |
| 6 | 푸시 | adapters에 `notify/fcm.py`. services는 `Notifier` 그대로 |

여섯 단계 모두 domain과 services의 모양이 바뀌지 않는다. 바뀌는 것은 구현 파일 추가와 경로 추가다. C(기능별 모듈)는 폴더가 요구사항과 1:1이라 보기 좋지만, 4단계 하나가 candles·settings·watchlist·devices·alerts 다섯 저장소를 다 읽는다. 다섯 모듈에 걸치는 유스케이스가 있으면 세로 경계가 종이 위에서만 산다.

**셋째, 가짜를 넣기 쉽다.** `create_app(settings, identity_source=, market_data=, notifier=)` 인자 세 개로 바깥을 모두 바꿀 수 있다. 테스트 63개 중 네트워크나 실제 DB 파일을 쓰는 것은 없다. 토스 401 재발급, 슬랙 500, 구글 토큰 검증이 모두 `httpx.MockTransport`나 가짜 클래스로 돈다. 면접에서 "외부 API를 어떻게 테스트했나"에 코드로 답할 수 있다.

**넷째, 혼자 쓰는 첫 버전이다.** 이력서에 남는 것은 "일봉 5년치 저장, 회원별 조건 검사, 푸시 알림, 테스트 N개"라는 숫자다. 폴더 이름을 바꾸는 일은 숫자가 되지 않는다. 구조는 기능을 막지 않을 만큼만 정하고 시간을 기능에 쓴다.

**다섯째, 나중에 B나 C로 가는 길이 막히지 않는다.** B로 가려면 `base.py`를 `domain/ports.py`로 옮기고 import 경로를 고치면 된다. C로 가려면 `accounts` 관련 파일(domain/accounts, account_repo, account_service, api/v1/accounts)을 한 폴더로 모으면 된다. 지금 파일이 이미 그 단위로 나뉘어 있어서 이동이지 재작성이 아니다.

## 5. 면접에서 한 문장으로

> "계층형에 저장소 패턴을 더했습니다. 도메인은 프레임워크를 모르고, 서비스는 Protocol만 알고, 구현은 조립 지점 두 곳에서만 고릅니다. Hexagonal과 원칙은 같지만 폴더 이름을 바꾸는 비용이 얻는 것보다 커서 이름은 그대로 두었습니다. 시세 출처를 토스에서 KIS로 바꿀 때 서비스 코드와 서비스 테스트를 한 줄도 안 고치는 것으로 그 선택이 맞았는지 확인할 계획입니다."

## 6. 아직 정하지 않은 것

ADR-0002 "다시 볼 때"와 같다. 작업 실행(Taskiq를 어떻게 할지), 저장(개발 DB는 MySQL로 정함, [ADR-0017](../../docs/adr/0017-mysql-for-development.md). 남은 것은 Alembic 도입 시점). 둘 다 plan.md 12번 1단계와 4단계 전에 정한다.
