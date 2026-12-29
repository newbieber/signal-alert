# signal 서버 아키텍처

서버는 계층형 아키텍처(Layered Architecture)로 나누고, 외부 연동은 포트·어댑터(Ports and Adapters)로 분리했다. 처음(ADR-0002)에는 저장소 패턴 이름(`repositories/`)을 썼고, 2026-11-10에 폴더 이름을 포트·어댑터로 바꿨다([ADR-0020](../../docs/adr/0020-adapters-and-ports.md)). 결정 기록은 [ADR-0002](../../docs/adr/0002-server-architecture.md), 폴더 표는 [README](../README.md#폴더)에 있고, 이 문서에는 **그림**과 **이 구조를 고른 이유**만 적는다.

## 1. 계층과 의존 방향

화살표는 "의존한다(import한다)"는 뜻이고, 화살표를 받는 쪽은 보내는 쪽을 모른다. 점선은 "구현한다"다.

그림은 **전체 그림 하나**와 **기능 묶음별 그림 다섯**으로 나눴다 (2026-12-29, [conventions 4-2번](../../docs/conventions.md#4-2-그림은-작게-나눈다)). 전체 그림은 계층끼리의 방향만 보여 주고, 어느 파일이 어느 포트를 쓰는지는 묶음별 그림에 있다. 포트의 전체 목록은 2번의 표와 `services/ports.py`가 원본이다.

### 1-1. 전체: 계층끼리의 방향

```mermaid
flowchart TD
    ENTRY["진입점 · 조립 지점<br/>cli.py, api/app.py의 create_app()"]
    API["api — HTTP<br/>미들웨어, api/v1의 경로와 스키마"]
    SVC["services — 유스케이스"]
    PORT["services/ports.py — 포트(Protocol)"]
    ADP["adapters — 구현체<br/>db, market_data, notify, queue, cache, identity"]
    DOM["domain — 순수 파이썬"]
    CORE["core — Settings, DB 엔진"]

    ENTRY --> API
    ENTRY --> SVC
    ENTRY -- "어떤 구현체를 쓸지 고른다" --> ADP
    API --> SVC
    SVC --> PORT
    ADP -. 구현 .-> PORT
    API --> DOM
    SVC --> DOM
    PORT --> DOM
    ADP --> DOM
    SVC --> CORE
    ADP --> CORE
```

그림에서 볼 것은 네 가지다.

- **domain은 어디에도 의존하지 않는다.** FastAPI, SQLAlchemy, httpx를 import하지 않으므로 지표 계산과 가입 규칙을 순수 파이썬만으로 테스트한다.
- **services는 포트에만 의존한다.** `check_service`는 토스나 슬랙 구현체가 아니라 `MarketDataSource`와 `Notifier` 포트를 받는다. 테스트 `test_services_import_only_allowed_modules`가 services의 import를 허용 목록(표준 라이브러리 + `signals.core`·`domain`·`services`)으로 검사한다. 2026-11-10 전에는 금지 목록 방식이어서 `symbol_repo`를 직접 import한 두 곳을 잡지 못했다 (ADR-0020).
- **DB 구조는 그림 밖의 `migrations/`(Alembic)가 바꾼다.** 서버와 CLI는 시작할 때 `db/schema.py`로 버전이 맞는지 확인만 한다 (3번의 세 번째 흐름).
- **어떤 구현체를 쓸지는 조립 지점 두 곳, `create_app`과 `cli`에서만 정한다.** 그래서 시세 출처를 KIS로 바꾸려면 "어댑터 파일 하나 추가 + 조립 지점 한 줄 변경"이면 된다 ([ADR-0001](../../docs/adr/0001-market-data-source.md)).

### 1-2. 회원

가입, 로그인, 열람·정정·처리정지·탈퇴, 처리방침과 이용약관.

```mermaid
flowchart TD
    R["api/v1/accounts.py<br/>/v1/accounts/*, /v1/privacy, /v1/terms"]
    D["api/deps.py<br/>로그인한 회원 넣어 주기"]
    S["account_service.py<br/>가입·로그인·인증(세션 만료)·탈퇴"]
    P1["AccountRepository"]
    P2["IdentitySource"]
    A1["db/account_repo.py<br/>members · sessions · access_logs"]
    A2["identity/google.py<br/>httpx"]
    DM["domain/accounts<br/>Member, 가입 규칙, 세션 만료 규칙,<br/>처리방침, 이용약관"]

    R --> S
    D --> S
    S --> P1
    R --> P2
    A1 -. 구현 .-> P1
    A2 -. 구현 .-> P2
    S --> DM
    R --> DM
```

- 구글에 묻는 일(`IdentitySource`)은 엔드포인트가 하고, 확인된 신원 정보를 서비스에 넘긴다. 나이와 약관 동의는 구글에 묻기 전에 확인한다.
- 매일 검사(`--once`)의 끝에 `purge_expired_sessions`가 만료된 세션을 지운다 (1-4).

### 1-3. 종목, 차트, 조회 수

종목 목록 맞추기, 검색, 일봉 쌓기, 차트, 종목 상세 조회 수.

```mermaid
flowchart TD
    R["api/v1/stocks.py<br/>/v1/symbols, /v1/symbols/{symbol}/chart"]
    C["cli.py<br/>--sync-stocks, --backfill, --collect, --flush-views"]
    S1["stock_service.py<br/>목록 맞추기, 검색"]
    S2["chart_service.py<br/>저장한 일봉을 쪽 단위로"]
    S3["candle_service.py<br/>백필(5년치), 매일 수집"]
    S4["view_service.py<br/>조회 수 세기, DB로 옮기기"]
    P1["StockRepository"]
    P2["CandleRepository"]
    P3["MarketDataSource · StockListSource"]
    P4["ViewCounter"]
    A1["db/stock_repo.py<br/>stocks · stock_view_days"]
    A2["db/candle_repo.py<br/>daily_candles · candle_backfills"]
    A3["market_data/toss.py (다음 kis.py)"]
    A4["cache/redis_views.py"]
    DM["domain/stocks<br/>ListedStock, StoredStock, DailyBar"]

    R --> S1 & S2 & S4
    C --> S1 & S3 & S4
    S1 --> P1 & P3
    S2 --> P1 & P2 & P3
    S3 --> P2 & P3
    S4 --> P4 & P1
    A1 -. 구현 .-> P1
    A2 -. 구현 .-> P2
    A3 -. 구현 .-> P3
    A4 -. 구현 .-> P4
    S1 --> DM
    S2 --> DM
```

- 검색과 차트는 저장해 둔 것만 읽는다. 차트가 시세를 부르는 것은 처음 여는 종목 한 번뿐이다.
- 조회 수는 Redis에 세었다가 하루 한 번 `stock_view_days`로 옮긴다. `SIGNAL_REDIS_URL`이 비면 세지 않는다.

### 1-4. 매일 검사와 알림

알림 요청, 매일 검사, 알림을 큐에 넣고 보내기, 개발용 측정.

```mermaid
flowchart TD
    C["cli.py<br/>--once, --schedule, --relay, --consume,<br/>--add-alert, --measure"]
    S1["check_service.py<br/>실행 잡기 → 판정 → 처음 켜진 것만 알림으로"]
    S2["relay_service.py<br/>큐에 안 넣은 알림 → 큐"]
    S3["consumer_service.py<br/>큐 → sent_at 확인 → 보내기"]
    S4["alert_request_service.py · measure_service.py<br/>schedule.py"]
    P1["AlertRequestSource · AlertRequestRepository"]
    P2["CheckRunRepository · AlertOutbox · AlertDeliveries"]
    P3["DailyCandleReader<br/>측정과 미리 보기는 MarketDataSource"]
    P4["AlertPublisher · AlertQueue"]
    P5["Notifier"]
    A1["db/alert_request_repo.py<br/>db/check_run_repo.py (check_runs · alerts)"]
    A3["db/candle_repo.py (저장한 일봉)<br/>측정과 미리 보기는 market_data/toss.py"]
    A4["queue/kafka.py (AWS에서는 SQS도 후보)"]
    A5["notify/slack.py · console.py (다음 fcm.py)"]
    DM["domain/checking<br/>Candle, 지표, System·Evaluation,<br/>report, measure, check_run"]

    C --> S1 & S2 & S3 & S4
    S1 --> P1 & P2 & P3
    S2 --> P2 & P4
    S3 --> P2 & P4 & P5
    S4 --> P1 & P3
    A1 -. 구현 .-> P1 & P2
    A3 -. 구현 .-> P3
    A4 -. 구현 .-> P4
    A5 -. 구현 .-> P5
    S1 --> DM
    S4 --> DM
```

- API 서버는 이 그림에 없다. 검사는 API 서버와 다른 프로세스가 돌린다 (ADR-0019).
- `--once`는 검사 전에 1-3의 `candle_service`로 일봉을 최신으로 만들고, 검사 뒤에 조회 수 옮기기(1-3)와 만료된 세션 지우기(1-2)를 한다.
- 흐름은 3번의 "매일 검사"에 있다.

### 1-5. 내 수치

매매법의 수치 선언 보기, 회원이 바꾼 값과 알림 조건 저장.

```mermaid
flowchart TD
    R["api/v1/settings.py<br/>/v1/methods, /v1/me/settings/{scope}"]
    RA["api/v1/accounts.py<br/>열람에 저장한 수치를 같이 보인다"]
    S["settings_service.py<br/>선언 목록, 읽기, 확인하고 저장, 열람"]
    P["SettingsRepository"]
    A["db/settings_repo.py<br/>member_settings"]
    DM["domain/checking<br/>settings.py(수치 선언과 확인),<br/>catalog.py(매매법 목록)"]

    R --> S
    RA --> S
    S --> P
    A -. 구현 .-> P
    S --> DM
```

- 저장소는 조립 지점이 아니라 엔드포인트가 요청의 DB 세션으로 만든다. 회원 저장소와 같은 방식이다.
- 매일 검사는 아직 이 값을 쓰지 않는다 (plan 12번 6단계).

### 1-6. 운영 기능: 공지·도움말, 앱 버전, 사용 지표, 요청 횟수

서비스를 굴리는 데 필요한 것들이다. 서로 기대지 않는다.

```mermaid
flowchart TD
    R1["api/v1/support.py<br/>/v1/notices, /v1/support"]
    R2["api/v1/releases.py<br/>/v1/app-versions/{platform}"]
    M["api/rate_limit.py<br/>미들웨어"]
    C["cli.py<br/>--add-notice, --notices, --usage"]
    S1["support_service.py<br/>공지 넣기·빼기, 지금 보일 것"]
    S2["usage_service.py<br/>이미 있는 데이터의 건수"]
    P1["NoticeRepository"]
    P2["UsageReader"]
    P3["RateCounter"]
    A1["db/notice_repo.py<br/>notices"]
    A2["db/usage_repo.py<br/>여러 테이블을 세기만"]
    A3["cache/redis_rate.py<br/>Redis가 없으면 memory_rate.py"]
    DM["domain/support, releases, limits<br/>공지·자주 묻는 질문, 버전 판정,<br/>요청 횟수 규칙"]

    R1 --> S1
    C --> S1 & S2
    S1 --> P1
    S2 --> P2
    M --> P3
    A1 -. 구현 .-> P1
    A2 -. 구현 .-> P2
    A3 -. 구현 .-> P3
    R1 --> DM
    R2 --> DM
    M --> DM
    S1 --> DM
```

- 앱 버전 판정은 저장소가 없다. 설정값과 도메인 함수만으로 답한다.
- 보안 헤더 미들웨어(`api/security_headers.py`)는 포트도 도메인도 쓰지 않아 그림에 없다. 요청이 지나는 순서는 3번의 첫 흐름에 있다.

## 2. 포트와 구현체의 짝

| 포트 (`services/ports.py`) | 하는 일 | 지금 구현체 | 다음 구현체 | 올라오는 예외 |
| --- | --- | --- | --- | --- |
| `AlertRequestSource` | 매일 검사가 볼 알림 요청 (종목·매매법·조건) | `SqlAlchemyAlertRequests` (`alert_requests`) | 회원 칸이 붙은 테이블 (4~6단계) | — |
| `AlertRequestRepository` | 알림 요청 넣기·빼기, commit | `SqlAlchemyAlertRequestRepository` | — | — |
| `CheckRunRepository` | 매일 검사 실행 잡기(`claim`)·끝내기(`finish`, 알림과 같이 `complete`). 같은 시장·거래일은 한 번만 | `SqlAlchemyCheckRuns` (`check_runs`, `alerts`) | — | — (못 잡으면 `None`) |
| `AlertOutbox` | 큐에 안 넣은 알림 하나를 잠그고 넣은 뒤 `published_at` 기록 (`publish_next`) | `SqlAlchemyAlertOutbox` (`alerts`) | — | 넣기 예외를 그대로 올림 |
| `AlertDeliveries` | 번호로 알림을 잠그고 `sent_at`이 빌 때만 보낸 뒤 기록 (`deliver`) | `SqlAlchemyAlertOutbox` (`alerts`) | — | 보내기 예외를 그대로 올림 |
| `AlertPublisher` | 알림 메시지를 큐에 넣고 받았다는 답까지 기다림 | `KafkaAlertPublisher` | SQS (AWS로 올릴 때 정함) | `QueueError` |
| `AlertQueue` | 큐에서 메시지 하나 읽기·ack(오프셋 커밋) | `KafkaAlertQueue` | SQS (AWS로 올릴 때 정함) | `QueueError` |
| `StockRepository` | 종목 목록(`stocks`) 맞추기, 검색, 날짜별 조회 수 더하기, commit | `SqlAlchemyStockRepository` | — | — |
| `StockListSource` | 거래소별 상장 종목 목록 | `TossMarketData` | `KisMarketData` | `MarketDataError` |
| `AccountRepository` | 회원·세션·접속기록, commit. 세션은 마지막으로 쓴 시각을 고쳐 적고 만료된 것을 지운다 ([ADR-0039](../../docs/adr/0039-session-expiry.md)) | `SqlAlchemyAccountRepository` | — | `RepositoryConflict` |
| `IdentitySource` | 인증 코드 → 검증된 신원 정보 | `GoogleIdentity` | 애플 | 도메인 `AccountError` |
| `MarketDataSource` | 일봉. 최근 것 한 번에, 또는 과거로 쪽 단위로 | `TossMarketData` | `KisMarketData` | `MarketDataError`, 한도에 걸리면 `RateLimited` |
| `CandleRepository` | 저장한 일봉(`daily_candles`)과 백필 완료 기록(`candle_backfills`). 쪽 하나를 한 트랜잭션으로 넣는다 ([ADR-0023](../../docs/adr/0023-daily-candles-and-backfill.md)) | `SqlAlchemyCandleRepository` | — | — |
| `DailyCandleReader` | 매일 검사가 판정에 쓸 일봉 읽기. 매일 검사는 저장한 일봉을, 미리 보기는 토스를 바로 쓴다 | `SqlAlchemyStoredDaily`, 미리 보기는 `TossMarketData` | — | `MarketDataError` |
| `SettingsRepository` | 회원이 바꾼 수치와 알림 조건(`member_settings`), commit ([ADR-0028](../../docs/adr/0028-member-settings-one-table.md)) | `SqlAlchemySettingsRepository` | — | — |
| `ViewCounter` | 종목 상세 조회 수. 같은 사람은 하루 한 번만 세고, 쌓인 숫자를 꺼내 준다 ([ADR-0025](../../docs/adr/0025-view-count-redis.md)) | `RedisViewCounter`. `SIGNAL_REDIS_URL`이 비면 세지 않는다 | — | `ViewCounterError` (부르는 쪽은 로그만 남기고 계속한다) |
| `Notifier` | 알림 글 한 건 | `SlackNotifier` | `FcmNotifier` | `NotifyError` |
| `NoticeRepository` | 공지 넣기·빼기·읽기, commit ([ADR-0038](../../docs/adr/0038-notices-faq-contact.md)) | `SqlAlchemyNoticeRepository` (`notices`) | — | — |
| `UsageReader` | 사용 지표용 건수 세기. 회원을 알아볼 값은 돌려주지 않는다 ([ADR-0037](../../docs/adr/0037-usage-metrics.md)) | `SqlAlchemyUsageReader` | — | — |
| `RateCounter` | 키를 한 번 세고 이번 창의 횟수와 남은 초를 돌려준다 ([ADR-0040](../../docs/adr/0040-rate-limit.md)) | `RedisRateCounter`, Redis가 없으면 `MemoryRateCounter` | — | `RateCounterError` (부르는 쪽은 막지 않고 통과시킨다) |

예외도 포트와 함께 정의한다. 서비스는 "토스가 403을 돌려줬다"는 사실 대신 "시세를 못 받았다"는 것만 알고 다음 종목으로 넘어간다.

`RateCounter`는 구현체를 설정으로 고른다. `SIGNAL_REDIS_URL`이 있으면 Redis, 없으면 메모리를 `create_app`이 넣는다. 시세 어댑터와 같은 방식이다.

## 3. 흐름 세 가지

### 요청 하나: `GET /v1/accounts/me`

모든 요청은 엔드포인트에 닿기 전에 미들웨어 세 겹을 지난다 (`api/app.py`).

```mermaid
flowchart LR
    C["앱 · 웹"] --> S["보안 헤더<br/>security_headers.py"]
    S --> O["CORS<br/>허용 출처는 설정"]
    O --> R["요청 횟수 제한<br/>rate_limit.py"]
    R --> E["엔드포인트"]
    R <--> RC[("RateCounter<br/>Redis · 메모리")]
    R -. "한도 초과" .-> X["429 + Retry-After"]
```

| 겹 | 하는 일 | 왜 이 자리인가 |
| --- | --- | --- |
| 보안 헤더 (가장 바깥) | 모든 응답에 `Content-Security-Policy`, `X-Content-Type-Options` 등을 붙인다. 로그인한 요청의 응답에는 `Cache-Control: no-store` ([ADR-0042](../../docs/adr/0042-security-headers.md)) | 안쪽에서 바로 끝나는 응답(429, CORS 확인 응답)에도 헤더가 붙어야 한다 |
| CORS | `SIGNAL_CORS_ORIGINS`에 있는 출처만 허용한다 | 429 응답에도 CORS 헤더가 붙어야 웹이 이유를 읽는다. 그래서 횟수 제한보다 바깥이다 |
| 요청 횟수 제한 | 한 주소가 1분에 일반 120번, 로그인·가입 10번. 넘으면 429 ([ADR-0040](../../docs/adr/0040-rate-limit.md)) | 엔드포인트와 DB에 닿기 전에 막는다 |

Starlette는 나중에 더한 미들웨어를 바깥에 세운다. 그래서 코드에는 횟수 제한, CORS, 보안 헤더 순서로 적혀 있다. 순서를 바꾸면 429 응답에서 CORS 헤더나 보안 헤더가 빠진다. 테스트가 둘 다 확인한다.

부가 기능이 죽어도 요청은 처리한다. 횟수를 세는 Redis에 닿지 못하면 제한 없이 통과시키고 로그를 1분에 한 번 남긴다. 조회 수를 세는 Redis가 죽어도 차트는 그대로 준다. 반대로 설정이 틀리면(앱 버전 정책의 버전 모양) 서버가 뜨지 않는다.

세 겹을 지난 뒤, 로그인이 필요한 엔드포인트는 토큰으로 회원을 찾으면서 세션이 만료됐는지 본다 ([ADR-0039](../../docs/adr/0039-session-expiry.md)).

```mermaid
sequenceDiagram
    participant App as 앱·웹
    participant MW as 미들웨어 세 겹
    participant API as api/v1/accounts.py
    participant Svc as AccountService
    participant Repo as SqlAlchemyAccountRepository
    participant DB as MySQL

    App->>MW: Authorization: Bearer 토큰
    MW->>MW: 횟수 세기 (한도를 넘으면 여기서 429)
    MW->>API: 통과
    API->>API: 세션 열기 (Depends)
    API->>Svc: authenticate(토큰)
    Svc->>Svc: sha256(토큰)
    Svc->>Repo: session_by_token_hash(해시)
    Repo->>DB: SELECT sessions, members
    DB-->>Repo: 행
    Repo-->>Svc: StoredSession (회원, 로그인한 시각, 마지막으로 쓴 시각)
    alt 30일 쓰지 않았거나 로그인한 지 90일
        Svc->>Repo: delete_session(해시) → commit()
        Svc-->>API: AuthRequired (이유)
        API-->>App: 401
    else 유효
        opt 마지막으로 쓴 지 한 시간이 넘음
            Svc->>Repo: touch_session(해시, 지금) → commit()
        end
        Svc->>Repo: add_log("view") → commit()
        Svc-->>API: Member, 접속기록
        API-->>MW: MemberResponse (JSON)
        MW-->>App: 보안 헤더와 Cache-Control: no-store를 붙여 응답
    end
```

로그인이 필요 없는 요청과 다른 엔드포인트도 같은 세 겹을 지난다. 엔드포인트 안에서 하는 일만 다르다.

| 요청 | 엔드포인트 안에서 | 눈여겨볼 것 |
| --- | --- | --- |
| `GET /v1/symbols?q=` | `stock_service.search_stocks`가 저장해 둔 `stocks`에서 찾는다 | 시세 API를 부르지 않는다. 순서에 최근 30일 조회 수를 쓴다 |
| `GET /v1/symbols/{symbol}/chart` | `chart_service.daily_chart`가 저장한 일봉을 쪽 단위로 준다 | 처음 여는 종목만 그 요청 안에서 시세를 한 번 부른다. 읽기, 시세 호출, 쓰기를 각각 짧은 DB 세션으로 해서 시세를 기다리는 동안 세션을 붙잡지 않는다 (ADR-0020, ADR-0023) |
| 위 요청의 첫 쪽 | 응답을 보낸 **뒤에** `view_service.record_view`가 조회 수를 센다 | 세는 일이 느리거나 실패해도 차트 응답은 기다리지 않는다. 누구인지는 회원 ID나 기기 ID의 해시로만 넘긴다 (ADR-0025) |
| `GET·PUT /v1/me/settings/{scope}` | `settings_service`가 수치를 확인하고 기본값과 다른 값만 저장한다 | 틀리면 422와 칸마다 문장. 수치의 선언은 도메인(`checking/settings.py`)에 있고 화면은 그 선언으로 입력 칸을 그린다 (ADR-0028) |

### 매일 검사: 스케줄러 → `--once` → `check_runs` → `alerts` → 릴레이 → Kafka → 소비자

```mermaid
sequenceDiagram
    participant Clock as 스케줄러 (--schedule, AWS는 EventBridge)
    participant CLI as cli --once
    participant Svc as execute_daily_check
    participant Runs as CheckRunRepository
    participant Req as AlertRequestSource
    participant Src as 일봉 (수집: 토스 → daily_candles, 읽기: daily_candles)
    participant Dom as domain/checking
    participant Box as AlertOutbox (릴레이)
    participant Q as Kafka signal.alerts
    participant Con as 소비자 (--consume)
    participant Ntf as Notifier (슬랙)

    Clock->>CLI: 07:10 한국시간 (수동 실행·다시 돌리기도 같은 입구)
    CLI->>Svc: execute_daily_check(alert_requests, check_runs, 저장한 일봉, refresh)
    Svc->>Req: list_requests()
    Req-->>Svc: AlertRequest[] (stocks 전체가 아니라 요청한 종목만, ADR-0022)
    loop 시장마다 (KR, US)
        Svc->>Runs: claim(시장, 마지막으로 끝난 거래일)
        alt 못 잡음 (다른 실행이 돌고 있음 · 이미 성공)
            Runs-->>Svc: None → "이미 시작됐거나 끝났습니다" 건너뜀 (정상)
        else 잡음 (새 행 INSERT · failed나 30분 넘은 running을 조건부 UPDATE)
            Runs-->>Svc: ClaimedRun
            Svc->>Src: refresh(그 시장 종목) — 토스에서 받아 daily_candles에 upsert (가장 최신 거래일과 겹칠 때까지, ADR-0023)
            Src-->>Svc: 토스만큼 최신이 된 종목들 (못 받은 종목은 판정 안 함 → 시세 실패)
            loop 수집된 종목마다
                Svc->>Src: await fetch_daily(symbol) — 저장한 일봉에서 읽음
                Src-->>Svc: Candle[] 또는 MarketDataError
                Svc->>Dom: completed_candles → System.check → Evaluation
                Dom-->>Svc: 처음 켜진 조건마다 PendingAlert (보내지 않음)
            end
            Svc->>Runs: complete(상태, 알림들) — alerts 행 넣기 + 상태 고치기를 한 트랜잭션에
        end
    end
    CLI->>Box: relay_alerts
    loop published_at이 빈 행마다 (FOR UPDATE SKIP LOCKED)
        Box->>Q: {"alert_id": N} (acks=all, 받았다는 답까지 기다림)
        Box->>Box: published_at 기록 → 커밋
    end
    CLI-->>Clock: 실패한 시장이나 큐 넣기 실패가 있으면 exit 1
    loop 따로 떠 있는 프로세스, 메시지마다
        Con->>Q: poll
        Q-->>Con: {"alert_id": N}
        Con->>Con: alerts N을 FOR UPDATE로 잠금. sent_at이 차 있으면 건너뜀
        Con->>Ntf: await send(글) (실패하면 같은 메시지를 기다렸다 다시)
        Con->>Con: sent_at 기록 → 커밋
        Con->>Q: 오프셋 커밋 (맨 뒤)
    end
```

- 판단은 DB가 한다. 처음 시작은 `(market, session_date)` 유일 제약에 걸리면 진 것이고, 넘겨받기는 조건까지 넣은 UPDATE 한 문장의 고친 행 수가 1이면 이긴 것이다. SELECT로 먼저 보지 않는다 (동시에 보면 둘 다 "없음"을 본다).
- failed: 예외가 났거나 종목 하나라도 시세를 못 받았을 때. 다시 돌리면 못 받은 종목만 새 알림이 생긴다. 이미 넣은 알림은 `alerts`의 중복 막기 키 `(stock_id, method, condition, dedupe_key)`가 막는다.
- 검사는 알림을 보내지 않는다. `alerts`에 넣는 것이 "보낼 일을 적는 것"이고, 커밋 뒤 릴레이가 큐에 넣는다. 그래서 "succeeded인데 알림이 없음"이나 "큐에는 있는데 기록이 없음"이 DB 안에서 생기지 않는다. 릴레이는 넣은 뒤 기록 전에 죽으면 한 번 더 넣는다(at-least-once).
- 소비자는 오프셋을 맨 뒤에 커밋한다. 같은 메시지를 다시 읽는 일은 생기지만 `sent_at`이 막아서, 슬랙에 한 번 더 가는 건 "보낸 뒤 `sent_at` 기록 전"에 죽었을 때뿐이다. 메시지에는 번호만 담고 글은 보내기 직전에 DB에서 읽는다 (ADR-0019 "만든 것 (2026-11-19)").
- 끝낼 때는 `started_at`이 내가 적은 값일 때만 고친다. 오래 걸려 다른 실행이 넘겨받았으면 그쪽 기록을 덮지 않는다.
- `--once --no-notify`는 미리 보기라서 DB에 쓰지 않고 알림 본문을 터미널에 바로 낸다(`execute_check`).
- `--once`는 검사 뒤에 검사 결과와 상관없는 정리 두 가지를 한다. Redis에 쌓인 조회 수를 DB로 옮기고(ADR-0025), 만료된 로그인 세션을 지운다(ADR-0039). 둘 다 실패해도 검사 결과는 그대로다.

API 서버는 검사를 돌리지 않는다(2026-11-18, ADR-0019). 예전에는 API 서버 lifespan의 일정 루프가 07:10에 Taskiq `InMemoryBroker`(같은 프로세스 함수 호출)로 검사를 돌렸고, 서버가 2대면 검사도 두 번 돌았다. `POST /checks`도 같이 없앴다. 배치 입구를 `--once` 하나로 두려는 것이다. 2026-11-19에 릴레이가 보내는 곳을 Kafka로 바꾸고 소비자(`--consume`)가 슬랙에 보내게 했다. 로컬에서 띄우는 프로세스는 API 서버, 스케줄러, 소비자 셋이다.

`await fetch_daily`로 기다리는 동안 이벤트 루프가 비어 있으므로, 같은 프로세스에서 CPU를 쓰지 않는 다른 일은 막히지 않는다. 이제 검사는 API 서버와 다른 프로세스라서, 검사가 오래 걸려도 `GET /v1/accounts/me`에는 영향이 없다.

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

**셋째, 가짜 객체(테스트 더블)를 넣기 쉽다.** `create_app(settings, identity_source=)`와 서비스 함수의 인자(`execute_daily_check(alert_requests, check_runs, source, notifier)`)로 외부 연동을 모두 갈아 끼울 수 있다. 테스트 가운데 네트워크나 개발 MySQL을 쓰는 테스트는 없다(2026-11-18 기준 142개). DB는 SQLite 메모리나 임시 파일을 쓴다. 토스 401 재발급, 슬랙 500, 구글 토큰 검증 모두 `httpx.MockTransport`나 가짜 클래스로 돌린다.

**넷째, 시간은 기능에 쓴다.** (2026-11-20 고침: 처음 제목은 "첫 버전은 혼자 쓴다"였다. 설계는 여러 사용자를 전제로 하므로(plan.md 6번) 사용자 수를 근거로 쓰지 않는다.) 폴더 이름을 바꾸는 일로 제품이 나아지지는 않는다. 그래서 구조는 기능 개발을 막지 않을 만큼만 정하고, 시간은 기능에 쓴다.

**다섯째, 나중에 B나 C로 옮겨 갈 길이 막히지 않는다.** B로 가려면 `base.py`를 `domain/ports.py`로 옮기고 import 경로를 고치면 되고, C로 가려면 `accounts` 관련 파일(domain/accounts, account_repo, account_service, api/v1/accounts)을 한 폴더로 모으면 된다. 파일이 이미 그 단위로 나뉘어 있으니 다시 짤 필요 없이 옮기기만 하면 된다.

## 5. 한 문단 요약

> "계층형으로 나누고, 외부 연동은 포트·어댑터로 분리했습니다. 도메인은 프레임워크에 의존하지 않고, 서비스는 Protocol로 정의한 포트에만 의존하며, 어떤 구현체를 쓸지는 조립 지점에서만 정합니다. 처음에는 원칙만 Hexagonal과 같게 하고 폴더 이름은 그대로 뒀는데, 이름이 하는 일과 달라 헷갈리고 금지 목록 테스트가 규칙 위반을 놓친 일이 생겨서 폴더 이름을 포트·어댑터로 바꾸고 검사도 허용 목록으로 바꿨습니다. 시세 출처를 토스에서 KIS로 바꿀 때 서비스 코드와 서비스 테스트를 한 줄도 고치지 않고 끝나는지로 이 구조가 맞는지 확인할 계획입니다."

## 6. 아직 정하지 않은 것

ADR-0002 "다시 볼 때"의 두 가지는 정했다. 저장은 개발 DB MySQL([ADR-0017](../../docs/adr/0017-mysql-for-development.md)) + Alembic(2026-11-18), 작업 실행은 배치 분리 + Outbox + Kafka([ADR-0019](../../docs/adr/0019-batch-outbox-kafka.md))다. 배치 분리와 `check_runs`, Taskiq 걷어 내기, `alerts` outbox와 릴레이는 2026-11-18에, Kafka와 소비자는 2026-11-19에 했다.

남은 것:

- `stocks`를 가리키는 테이블이 늘 때 티커 재사용(폐지된 티커를 다른 회사가 받음)을 어떻게 구분할지 ([ADR-0022](../../docs/adr/0022-stock-list-and-alert-requests.md) "다시 볼 때").
- `daily_candles`의 자연키 `(symbol, session_date)`와 알림 요청의 `stock_id`를 맞출지 (3단계).
