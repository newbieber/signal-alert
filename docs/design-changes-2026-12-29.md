# 설계 변경 기록 — 2026-12-29

점검 목록([docs/dev-checklist](dev-checklist/README.md))의 빈 곳을 채우면서 하루 동안 바뀌거나 더해진 설계를 한 곳에 모았다.

- 기간: 2026-12-29, 커밋 `b98c1e2` 다음부터 `1733b92`까지 (32건)
- 이 문서는 **무엇이 어디에 생겼고 서로 어떻게 이어지는지**를 적는다. 왜 그렇게 정했는지는 각 ADR이 원본이다. 여기에 다시 쓰지 않고 링크한다.
- 이 문서 뒤에 설계가 또 바뀌면 이 파일을 고치지 않는다. 그때의 ADR이 원본이고, 필요하면 같은 형식으로 새 파일을 쓴다.

## 1. 한눈에

| 묶음 | 바뀐 것 | 결정 |
| --- | --- | --- |
| 환경 | 서버 주소와 허용 출처를 코드에서 설정으로 | (ADR 없음, 3번) |
| 자동화 | CI, 의존성 취약점 검사 | (ADR 없음, 9번) |
| 웹 구조 | 화면마다 주소, 로그인 상태를 한 곳에서 | [ADR-0033](adr/0033-web-routes.md) |
| 성능 | 목표값과 재는 도구 | [ADR-0034](adr/0034-performance-targets.md) |
| 지원 범위 | 안드로이드 8.0, iOS 15.0, 브라우저 기준 | [ADR-0035](adr/0035-support-range.md) |
| 앱 업데이트 | 서버가 판정하고 앱이 따른다 | [ADR-0036](adr/0036-app-update-policy.md) |
| 사용 지표 | 이미 있는 데이터를 세기만 | [ADR-0037](adr/0037-usage-metrics.md) |
| 공지·도움말·문의 | 서버가 내려 주고 문의는 메일 | [ADR-0038](adr/0038-notices-faq-contact.md) |
| 세션 | 30일 쓰지 않거나 90일이면 만료 | [ADR-0039](adr/0039-session-expiry.md) |
| 요청 횟수 제한 | 한 주소가 1분에 120번, 로그인 10번 | [ADR-0040](adr/0040-rate-limit.md) |
| 이용약관 | 초안과 가입 동의 기록 | [ADR-0041](adr/0041-terms-of-service.md) |
| 보안 헤더 | 서버 응답과 웹 페이지 | [ADR-0042](adr/0042-security-headers.md) |
| 오픈소스 라이선스 | 웹에 라이선스 화면, 목록은 빌드할 때 만든다 | [ADR-0043](adr/0043-open-source-licenses.md) |

계층 구조(ADR-0002, 0020, 0027)는 바뀌지 않았다. 새 코드는 모두 기존 계층 안에 들어갔고, 계층 규칙을 검사하는 테스트가 그대로 통과한다. 바뀐 것은 계층 **바깥의 틀**(요청이 지나는 길, 설정, 배포 전 검사)과 **새 기능 묶음**이다.

## 2. 요청이 지나는 길 (서버)

가장 크게 바뀐 곳이다. 전에는 CORS 하나만 지나 바로 엔드포인트로 갔다. 지금은 세 겹을 지난다. 지금의 모습은 [server/docs/architecture.md](../server/docs/architecture.md) 3번이 원본이고, 여기는 그날 바뀐 것의 기록이다.

```mermaid
flowchart LR
    C["앱 · 웹"] --> S["보안 헤더<br/>(ADR-0042)"]
    S --> O["CORS<br/>허용 출처는 설정"]
    O --> R["요청 횟수 제한<br/>(ADR-0040)"]
    R --> E["엔드포인트"]
    E --> A["인증<br/>세션 만료 확인<br/>(ADR-0039)"]
    A --> U["서비스 → 저장소"]
    R -. "한도 초과" .-> X["429 + Retry-After"]
    A -. "만료" .-> Y["401 + 이유<br/>세션 삭제"]
    R <--> RD[("Redis<br/>없으면 메모리")]
```

순서에는 이유가 있다 (`server/src/signals/api/app.py`).

| 겹 | 왜 이 자리인가 |
| --- | --- |
| 보안 헤더 (가장 바깥) | 안쪽에서 바로 끝나는 응답(429, CORS 확인 응답)에도 헤더가 붙어야 한다 |
| CORS | 429 응답에도 CORS 헤더가 붙어야 웹이 이유를 읽는다. 그래서 횟수 제한보다 바깥이다 |
| 요청 횟수 제한 | 엔드포인트와 DB에 닿기 전에 막는다 |
| 인증 (엔드포인트 안) | 로그인이 필요한 엔드포인트만 거친다. 만료된 세션은 여기서 지운다 |

**실패했을 때의 방향을 통일했다.** 부가 기능이 죽어도 본 기능은 돈다.

| 죽은 것 | 동작 |
| --- | --- |
| Redis (횟수를 세는 곳) | 제한 없이 통과시킨다. 로그는 1분에 한 번 |
| Redis (조회 수) | 세지 않고 차트는 그대로 준다 (전부터 그랬다) |
| 업데이트 확인 API | 앱이 3초 기다리고 그대로 켠다 |
| 공지·도움말 API | 앱이 이유와 [다시 시도]를 보인다. 다른 화면은 그대로다 |

반대로 **설정이 틀리면 서버가 뜨지 않는다.** 앱 버전 정책의 버전이 `1.2.3` 모양이 아니면 시작할 때 멈춘다. 틀린 설정으로 뜬 서버가 모든 앱을 막는 것보다 낫다.

## 3. 설정으로 뺀 것

코드에 박혀 있던 값과 새 기능의 값이 모두 환경 변수로 나왔다. 환경(로컬, 스테이징, 운영)의 차이는 이 값들로만 둔다.

### 서버 (`server/.env`)

| 변수 | 기본값 | 뜻 | 결정 |
| --- | --- | --- | --- |
| `SIGNAL_CORS_ORIGINS` | 로컬 Vite 주소 둘 | 브라우저에서 불러도 되는 웹 주소. 쉼표로 나눈다. `*`는 무시한다 | 3번 |
| `SIGNAL_RATE_LIMIT` | 120 | 한 주소가 1분에 부를 수 있는 횟수. 0이면 끔 | ADR-0040 |
| `SIGNAL_AUTH_RATE_LIMIT` | 10 | 로그인·가입의 한도 | ADR-0040 |
| `SIGNAL_CLIENT_IP_HEADER` | 비어 있음 | 프록시 뒤에서 원래 주소를 읽을 헤더 이름 | ADR-0040 |
| `SIGNAL_HSTS` | false | HTTPS로만 오라는 헤더를 붙일지 | ADR-0042 |
| `SIGNAL_ANDROID_MIN_VERSION` 등 6개 | `0.0.0`, 비어 있음 | 플랫폼별 최소·최신 버전과 스토어 주소 | ADR-0036 |
| `SIGNAL_SUPPORT_CONTACT` | 비어 있음 | 문의 메일 주소. 비우면 `SIGNAL_PRIVACY_CONTACT` | ADR-0038 |

### 웹 (빌드할 때)

| 변수 | 기본값 | 뜻 |
| --- | --- | --- |
| `VITE_SERVER_URL` | `http://127.0.0.1:8010` | 서버 주소. CSP의 허용 출처에도 이 값이 들어간다 |

### 앱 (빌드할 때)

| 변수 | 기본값 | 뜻 |
| --- | --- | --- |
| `--dart-define=SIGNAL_SERVER_URL` | `http://127.0.0.1:8010` | 서버 주소 (`adapters/http/server_base.dart`) |

**배포할 때 반드시 정해야 하는 값**: `SIGNAL_CORS_ORIGINS`, `VITE_SERVER_URL`, `SIGNAL_SERVER_URL`, 프록시가 있으면 `SIGNAL_CLIENT_IP_HEADER`, HTTPS면 `SIGNAL_HSTS`. 프록시가 있는데 헤더 설정을 빼먹으면 모든 사용자가 한 주소로 세어져 한꺼번에 막힌다.

## 4. 서버에 더해진 것

### 4-1. 도메인 묶음

`domain` 아래에 묶음 셋이 생기고 `accounts`에 파일 둘이 늘었다. 모두 순수 함수와 자료형이다.

| 위치 | 하는 일 | 결정 |
| --- | --- | --- |
| `domain/releases/versions.py` | 버전 비교, 업데이트 판정(`required`·`recommended`·`none`) | ADR-0036 |
| `domain/support/notice.py` | 공지의 보이는 기간, 제목·본문 한도 | ADR-0038 |
| `domain/support/faq.py` | 자주 묻는 질문 7개의 본문 | ADR-0038 |
| `domain/limits/rate.py` | 요청을 어느 묶음으로 셀지, 주소 고르기, 키 만들기 | ADR-0040 |
| `domain/accounts/session.py` | 세션 만료 규칙(30일, 90일, 한 시간에 한 번 기록) | ADR-0039 |
| `domain/accounts/terms.py` | 이용약관 본문(초안)과 버전 | ADR-0041 |

**글의 원본을 서버에 둔다는 원칙이 생겼다.** 자주 묻는 질문과 이용약관은 서버 한 곳에만 있고 앱과 웹이 받아서 보인다. 고쳐도 앱을 다시 내보내지 않는다. 처리방침은 전부터 서버·앱·웹 세 곳에 같은 글이 있어서 고칠 때마다 셋을 맞춰야 하는데, 이번에도 그렇게 고쳤다. 다음에 손댈 때 처리방침도 서버 한 곳으로 모으는 것이 맞다.

### 4-2. 포트와 구현체

| 포트 (`services/ports.py`) | 구현체 | 쓰는 곳 |
| --- | --- | --- |
| `NoticeRepository` | `adapters/db/notice_repo.py` | 공지 넣기·빼기·읽기 |
| `UsageReader` | `adapters/db/usage_repo.py` | 사용 지표 세기 |
| `RateCounter` | `adapters/cache/redis_rate.py`, `adapters/cache/memory_rate.py` | 요청 횟수 세기 |
| `AccountRepository` (메서드 추가) | `adapters/db/account_repo.py` | 세션 읽기·기록·만료 지우기 |

`RateCounter`는 구현체가 둘이다. `SIGNAL_REDIS_URL`이 있으면 Redis, 없으면 메모리를 `create_app`이 고른다. 설정을 보고 조립 지점 한 곳에서 구현체를 고르는 것은 시세 어댑터(ADR-0016)와 같은 방식이다.

### 4-3. 엔드포인트

모두 로그인 없이 부른다. 가입 전이나 앱이 켜질 때 필요한 것들이다.

| 주소 | 주는 것 | 결정 |
| --- | --- | --- |
| `GET /v1/app-versions/{platform}?current=` | 업데이트 판정, 최소·최신 버전, 스토어 주소 | ADR-0036 |
| `GET /v1/notices` | 지금 보이는 공지 (새 것부터 20개까지) | ADR-0038 |
| `GET /v1/support` | 자주 묻는 질문, 문의 메일 주소 | ADR-0038 |
| `GET /v1/terms` | 이용약관 본문과 버전 | ADR-0041 |

**바뀐 계약** (이미 있던 엔드포인트).

| 주소 | 바뀐 것 |
| --- | --- |
| `POST /v1/accounts/signup` | 요청에 `terms_agreed`가 **있어야 한다.** 없으면 422, false면 400 |
| 회원을 돌려주는 모든 응답 | `terms_version`, `terms_agreed_at`가 늘었다 (없으면 null) |
| 로그인이 필요한 모든 엔드포인트 | 만료된 세션이면 401과 이유. 응답에 `Cache-Control: no-store` |
| 모든 엔드포인트 | 한도를 넘으면 429와 `Retry-After`. 보안 헤더가 붙는다 |

가입 요청의 변경은 ADR-0009의 "더하기만 한다"를 어긴다. 필수 값을 더했기 때문이다. 아직 나간 앱이 없어서 했고, 앱이 나간 뒤에는 이렇게 바꾸지 않는다.

### 4-4. 데이터

마이그레이션 셋. 모두 되돌릴 수 있다.

| 변경 | 내용 | 결정 |
| --- | --- | --- |
| `notices` 테이블 (새로) | `id`, `title`, `body`, `starts_at`, `ends_at`(비면 뺄 때까지), `created_at`. 회원과 묶이지 않는다 | ADR-0038 |
| `sessions.last_used_at` (열 추가) | 마지막으로 쓴 순간. 한 시간에 한 번만 고쳐 적는다. 비면 로그인한 시각을 쓴다 | ADR-0039 |
| `members.terms_version`, `terms_agreed_at` (열 추가) | 가입할 때 동의한 약관의 버전과 시각. 약관 전에 가입했으면 비어 있다 | ADR-0041 |

Redis에는 키가 하나 늘었다: `rate:{묶음}:{주소의 해시}`. 60초 뒤 저절로 사라진다. 주소 원문은 저장하지 않는다.

새로 저장하는 개인정보는 세 가지다: 세션을 마지막으로 쓴 시각, 약관 동의 기록, 그리고 잠깐 쓰는 접속 주소의 해시. 셋 다 처리방침에 적고 버전을 2026-12-29로 올렸다.

### 4-5. 명령

| 명령 | 하는 일 | 결정 |
| --- | --- | --- |
| `signal --add-notice 제목 --body 본문 [--until 날짜]` | 공지를 넣는다 | ADR-0038 |
| `signal --notices`, `--remove-notice 번호` | 목록, 빼기 | ADR-0038 |
| `signal --usage [--days N]` | 최근 기간의 가입·로그인·알림 등 건수 | ADR-0037 |
| `python scripts/measure_api.py` | API 응답 시간 p50·p95 | ADR-0034 |

매일 검사(`--once`)의 끝에 **만료된 세션을 지우는 단계**가 하나 늘었다. 조회 수 옮기기와 같은 자리이고, 검사 결과와 상관없이 돈다.

## 5. 앱에 더해진 것

계층(ADR-0027)은 그대로다. 묶음 둘이 포트·어댑터·서비스·화면을 한 벌씩 갖고 들어왔고, `adapters/platform`이라는 폴더가 새로 생겼다.

```mermaid
flowchart TB
    M["main.dart"] --> AP["SignalApp<br/>(조립 지점)"]
    AP --> SG["SplashGate"]
    SG --> UG["UpdateGate<br/>(ADR-0036)"]
    UG --> RT["라우터 → 화면"]
    UG -. "켜질 때 한 번" .-> US["UpdateService"]
    US --> UA["UpdateApi"]
    US --> SL["StoreLauncher"]
    RT --> SS["SupportScreen<br/>(ADR-0038)"]
    RT --> TS["TermsScreen<br/>(ADR-0041)"]
    SS --> SV["SupportService"]
    SV --> SA["SupportApi"]
    SV --> ML["MailLauncher"]
    TS --> AS["AccountService"]
```

| 묶음 | 도메인 | 포트 | 어댑터 | 서비스 | 화면 |
| --- | --- | --- | --- | --- | --- |
| 업데이트 | `app_update.dart` | `update_gateway`, `store_opener` | `http/update_api`, `platform/store_launcher` | `update_service` | `ui/update/update_gate` |
| 공지·도움말 | `support.dart` | `support_gateway`, `contact_opener` | `http/support_api`, `platform/mail_launcher` | `support_service` | `ui/support/support_screen` |
| 이용약관 | `account.dart`에 추가 | `account_gateway`에 추가 | `http/account_api`에 추가 | `account_service`에 추가 | `ui/settings/terms_screen` |

바뀐 구조 세 가지.

- **`adapters/platform`**: 서버가 아니라 기기의 다른 앱(스토어, 메일)을 여는 어댑터를 둔다. 전에는 어댑터가 `http`와 `storage`뿐이었다. 계층 검사 테스트의 허용 목록에 `url_launcher`를 더했다.
- **`UpdateGate`**: 앱 전체를 감싸는 겹이 하나 늘었다. `SplashGate` 안쪽, 라우터 바깥이다. 강제 업데이트일 때 어떤 화면에 있든 막아야 해서 라우터 바깥에 둔다.
- **`app/version.dart`**: 앱의 지금 버전을 상수로 둔다. `pubspec.yaml`과 같아야 하고 테스트가 확인한다.

화면 경로는 둘이 늘었다: `/settings/support`, `/settings/terms`. 둘 다 로그인 없이 열린다. 가입 화면에는 필수 동의 칸이 하나 늘었다.

**외부 주소를 여는 규칙**: 서버가 준 주소라도 모양을 확인하고 연다. 스토어 주소는 `https`만, 문의 주소는 메일 주소 모양일 때만 연다. 서버 설정이 잘못돼도 앱이 엉뚱한 것을 열지 않는다.

## 6. 웹에 더해진 것

웹은 구조가 바뀌었다. 전에는 `AuthScreen` 하나가 로그인 상태, 화면 전환, 서버 호출을 모두 들고 있었다.

```mermaid
flowchart TB
    A["App.tsx<br/>주소에 맞는 화면을 고른다"] --> RO["routes.ts<br/>주소 ↔ 화면, 로그인 상태에 따른 이동<br/>(순수 함수)"]
    A --> UP["usePath.ts<br/>History API"]
    A --> SE["useSession.ts<br/>로그인 상태, 토큰"]
    A --> AU["AuthScreen"]
    A --> AH["AccountHome"]
    A --> PP["PrivacyPolicy"]
    A --> TE["Terms"]
    A --> LI["Licenses"]
    A --> NF["NotFound"]
    AH -. "401" .-> A
    VC["vite.config.ts"] --> CS["csp.ts<br/>CSP 규칙 (순수 함수)"]
    VC --> OL["ossLicenses.ts<br/>라이선스 목록 (빌드할 때)"]
    OL -. "virtual:oss-licenses" .-> LI
```

| 파일 | 맡은 일 | 결정 |
| --- | --- | --- |
| `routes.ts` | 주소와 화면의 짝, 로그인 상태와 맞지 않을 때 보낼 곳, 탭 제목, 검색 수집 여부 | ADR-0033 |
| `usePath.ts` | 지금 주소와 주소 바꾸기 | ADR-0033 |
| `useSession.ts` | 로그인 상태. `AuthScreen`에서 꺼냈다 | ADR-0033 |
| `csp.ts` | 페이지의 CSP와 응답 헤더 목록 | ADR-0042 |
| `ossLicenses.ts` | 브라우저로 나가는 라이브러리의 라이선스 목록. 빌드할 때만 돈다 | ADR-0043 |
| `accountApi.ts`의 `ApiError` | 서버의 거절을 상태 코드와 함께 던진다. 401이면 로그인이 끝난 것이다 | ADR-0039 |

주소는 `/`, `/signup`, `/account`, `/privacy`, `/terms`, `/licenses`와 그 밖(찾을 수 없는 주소)이다.

**규칙을 순수 함수로 빼는 방식이 자리 잡았다.** `routes.ts`와 `csp.ts`는 React를 모르고, Node에 들어 있는 테스트 도구로 바로 검사한다. 화면은 이 함수의 결과만 따른다. 웹에 규칙이 더 생기면 같은 방식으로 둔다.

세션이 만료됐을 때의 흐름: 로그인한 화면에서 서버가 401을 주면 `AccountHome`이 위로 알리고, `App`이 토큰을 지우고 이유를 로그인 화면에 넘긴다.

빌드도 바뀌었다. `vite.config.ts`가 `csp.ts`에서 규칙을 가져와 빌드한 페이지에 넣고, `npm run preview`에는 배포 서버가 붙여야 하는 헤더를 그대로 붙인다. 라이선스 화면의 목록도 `vite.config.ts`가 `node_modules`를 읽어 가상 모듈로 넘긴다. 확인할 수 없는 라이선스나 GPL 계열이 있으면 빌드가 멈춘다 (ADR-0043).

## 7. 앱·웹·서버가 같이 지키는 것

기능 하나가 세 곳에 걸쳐 있는 것들이다. 한 곳만 고치면 어긋난다.

| 약속 | 서버 | 앱 | 웹 |
| --- | --- | --- | --- |
| 업데이트 판정은 서버가 한다 | 버전을 비교해 `update`를 준다 | `update` 값만 따르고 직접 비교하지 않는다. 모르는 값은 `none` | 해당 없음 |
| 가입하려면 약관에 동의한다 | `terms_agreed`가 없거나 false면 거절 | 동의 칸을 채워야 보낸다 | 같다 |
| 세션은 만료된다 | 401과 이유를 주고 세션을 지운다 | 아직 로그인이 없다. 만들 때 401 처리를 넣는다 | 토큰을 지우고 로그인 화면으로 |
| 한도를 넘으면 기다린다 | 429와 `Retry-After` | 서버가 준 이유를 그대로 보인다 | 같다 |
| 글의 원본은 서버다 | 약관, 자주 묻는 질문, 공지 | 받아서 보인다 | 약관을 받아서 보인다 |
| 서버 주소는 설정이다 | 허용 출처를 설정에서 읽는다 | `SIGNAL_SERVER_URL` | `VITE_SERVER_URL` (CSP에도 들어간다) |

## 8. 운영과 문서

| 더해진 것 | 위치 |
| --- | --- |
| 올릴 때마다 포맷·린트·테스트·취약점 검사, 매주 한 번 취약점 검사 | `.github/workflows/ci.yml` |
| 출시 전에 사람이 확인하는 순서 | [release-checklist.md](release-checklist.md) |
| 증상별 조치, 공지 넣기, 옛 앱 막기, 키가 샜을 때 | [runbook.md](runbook.md) |
| 점검 목록과 항목별 상태, 진행 지표 | [dev-checklist/](dev-checklist/README.md) |
| 작업할 때 읽을 문서와 상태를 고치는 규칙 | `CLAUDE.md` |

CI는 서버 테스트를 SQLite와 실제 MySQL·Redis 양쪽에 돌린다. 로컬에서는 MySQL·Redis용 테스트가 건너뛰어지므로, 저장소 쿼리를 바꾸면 CI 결과까지 봐야 한다.

## 9. 숫자

| | 시작할 때 | 지금 |
| --- | --- | --- |
| 자동 테스트 | 287개 (서버 227, 앱 60, 웹 0) | 436개 (서버 319, 앱 98, 웹 19) |
| 결정 기록 | 32건 | 43건 |
| 마이그레이션 | 7개 | 10개 |
| 서버 엔드포인트 | 15개 | 19개 |
| 서버 설정값 | 11개 | 23개 |
| 점검 목록 완료 / 미완 | 17 / 20 | 27 / 7 |

## 10. 설계에 남은 빚

오늘의 변경으로 생겼거나 드러난 것이다. 배포하기 전에 정하거나 갚아야 한다.

| 빚 | 왜 남았나 | 언제 |
| --- | --- | --- |
| 이용약관이 법률 검토 전의 초안이다 | 구조(동의, 저장, 화면)를 먼저 만들었다 | 다른 사람에게 열기 전 ([ADR-0041](adr/0041-terms-of-service.md)의 목록) |
| 처리방침 글이 서버·앱·웹 세 곳에 있다 | 전부터 그랬고 이번에도 셋을 같이 고쳤다 | 다음에 처리방침을 고칠 때 서버 한 곳으로 모은다 |
| 약관이나 방침을 바꿨을 때 다시 동의받는 흐름이 없다 | 가입할 때만 받는다 | 약관을 처음 바꿀 때 |
| 구글 로그인이 CSP 아래에서 되는지 확인하지 못했다 | 구글 설정이 있어야 눌러 볼 수 있다 | 구글 설정을 넣을 때 |
| 프록시 뒤에서의 주소 판별을 실제로 돌려 보지 못했다 | 배포 환경이 없다 | 배포 환경을 정할 때 |
| 웹을 내보내는 서버의 응답 헤더가 설정되지 않았다 | 배포 환경이 없다. 지금은 페이지 안의 CSP만 적용된다 | 배포할 때 |
| 앱이 401(세션 만료)을 처리하지 않는다 | 앱에 로그인이 아직 없다 | 앱 로그인을 만들 때 |
| 앱의 로그인 토큰을 안전하게 보관할 곳이 없다 | 같다 | 앱 로그인을 만들 때 |
| API 문서 화면(`/docs`)이 운영에서도 열린다 | 정하지 않았다 | 배포할 때 |
| 사용 지표가 건수뿐이라 다시 온 비율을 모른다 | 행동을 기록하려면 처리방침을 먼저 고쳐야 한다 | 처리방침을 고칠 때 ([ADR-0037](adr/0037-usage-metrics.md)) |
