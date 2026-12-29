# signal 컨벤션

- 상태: 정함 (2026-11-10)
- 고른 이유: [ADR-0008](adr/0008-conventions.md) 컨벤션 구조와 도구, [ADR-0009](adr/0009-api-contract.md) API 계약, [ADR-0010](adr/0010-glossary.md) 용어 통일, [ADR-0011](adr/0011-db-conventions.md) DB, [ADR-0012](adr/0012-utc-everywhere.md)·[ADR-0013](adr/0013-client-time-rules.md) 시각
- 대상: `server/`(Python), `app/`(Flutter·Dart), `web/`(React·TypeScript)

## 0. 읽는 법

규칙은 두 가지로 나뉜다.

| 구분 | 무엇 | 원본 |
| --- | --- | --- |
| 공통 | 언어와 상관없는 것: 커밋, 주석·문서, 큰 폴더 구조, API 계약, 용어, 테스트 이름, 로그, DB | **이 문서** |
| 언어별 | 언어마다 관례가 다른 것: 파일·변수·함수 이름, 들여쓰기, 줄 길이, import 순서 | 각 언어의 공식 관례 + **도구 설정 파일** |

언어별 스타일은 사람이 외우지 않고, 포매터가 고치고 린터가 잡게 둔다. 도구 설정 파일이 곧 컨벤션이다.

| 프로젝트 | 포매터·린터 | 설정 파일 | 공식 관례 |
| --- | --- | --- | --- |
| server | ruff (format + lint) | `server/pyproject.toml`의 `[tool.ruff]` | PEP 8 |
| app | `dart format` + `flutter analyze`(flutter_lints) | `app/analysis_options.yaml` | Effective Dart |
| web | Biome (format + lint) + `tsc --noEmit` | `web/biome.json` | TypeScript·React 공통 관례 |

줄 길이는 셋 다 **120**이다.

## 1. 폴더·파일 이름

### 공통

- 프로젝트 문서는 `docs/` 아래: `docs/adr/`(결정), `docs/screens/`(화면 기획). 서버 내부 문서는 `server/docs/`.
- ADR 파일은 `NNNN-영어-kebab-case.md` (예: `0003-app-navigation.md`). 번호는 이어 붙이고 다시 쓰지 않는다.
- 문서 파일 이름은 영어 kebab-case 또는 한 단어 (`plan.md`, `accounts-privacy.md`).

### 언어별

| | 파일 | 폴더 | 예 |
| --- | --- | --- | --- |
| Python | `snake_case.py` | `snake_case` 패키지 | `check_service.py`, `domain/checking/` |
| Dart | `snake_case.dart` | `snake_case`. `lib/`는 `app`·`domain`·`ports`·`services`·`adapters`·`ui` 계층 폴더로 나눈다 ([ADR-0027](adr/0027-app-layers-ports-adapters.md)) | `ui/home/home_screen.dart`, `adapters/http/account_api.dart` |
| TypeScript | React 컴포넌트는 `PascalCase.tsx`, 그 밖은 `camelCase.ts` | `camelCase` | `AccountHome.tsx`, `accountApi.ts` |
| 테스트 | Python `tests/test_모듈.py`, Dart `test/화면_test.dart` | | `test_market.py`, `shell_test.dart` |

## 2. 변수·함수·클래스 이름

| | Python | Dart | TypeScript |
| --- | --- | --- | --- |
| 변수·함수 | `snake_case` | `lowerCamelCase` | `camelCase` |
| 클래스·타입 | `PascalCase` | `PascalCase` | `PascalCase` |
| 상수 | `UPPER_SNAKE_CASE` | `lowerCamelCase` (Effective Dart) | `camelCase`, 모듈 밖으로 나가는 고정값만 `UPPER_SNAKE_CASE` |
| 숨김(모듈 안에서만) | 앞에 `_` | 앞에 `_` (라이브러리 비공개) | `export`하지 않음 |
| Enum 값 | `UPPER_SNAKE_CASE` 또는 `Literal["kr"]` | `lowerCamelCase` | 문자열 리터럴 유니온 |

공통 규칙:

- **이름은 [용어집](#8-용어집)의 영어를 쓴다.** 같은 것을 두 이름으로 부르지 않는다.
- 함수는 동사로 시작한다: `fetch_daily`, `buildRouter`, `correctMarketing`.
- 불리언은 질문처럼 읽히게 짓는다: `signedIn`, `needsIntro`, `processing_suspended`, `is_ready`.
- 줄임말은 용어집에 있는 것만 (`id`, `url`, `api`, `rsi`, `macd`). 나머지는 풀어 쓴다.
- 한 글자 이름은 짧은 반복문의 `i`나 수학식 안에서만 쓴다.

## 3. 포맷·스타일

포매터가 정하므로 사람이 손으로 고치지 않는다. 커밋 전에 [11번 확인 명령](#11-커밋-전-확인)을 돌린다.

| | 들여쓰기 | 따옴표 | 줄 길이 | import 정렬 |
| --- | --- | --- | --- | --- |
| Python | 공백 4 | 큰따옴표 | 120 (긴 한국어 독스트링·문자열은 그대로 둔다) | ruff `I` |
| Dart | 공백 2 | 작은따옴표 (Dart 관례) | 120 | `dart format` |
| TypeScript | 공백 2 | 큰따옴표, 세미콜론 씀 | 120 | Biome `organizeImports` |

- 줄바꿈은 LF (`.gitattributes`). 파일 끝은 줄바꿈 하나.
- 타입은 명시한다. Python은 함수 인자·반환에 타입 힌트, Dart·TS는 공개 API에 타입.

## 4. 주석·문서

- **한국어로 쓴다.** 코드 이름은 영어, 설명은 한국어.
- **현업에서 쓰는 용어를 그대로 쓴다** ([ADR-0021](adr/0021-natural-korean-docs.md)). 외래어라도 한국 개발자가 실제로 쓰는 말이면 그 말을 쓰고, 처음 나올 때만 한 줄로 풀어 준다. 억지로 우리말을 만들지 않는다. 쓸 말은 [8번 "설계 용어"](#8-용어집) 표에 있다.
  - 좋음: `services는 포트(인터페이스)만 import한다.`
  - 피함: `services는 바깥 것의 모양만 import한다.`
- **번역투를 피한다.** 영어 문장 구조를 그대로 옮기지 않는다.
  - 무생물 주어 + "~이다"로 끝나는 명사문: "판정 결과는 구조다." → "판정 결과를 문장 대신 구조화된 데이터로 돌려준다."
  - "~를 가진다", "~에 대해", "~하는 것은 ~이다", 지나친 피동("~되어진다")은 풀어 쓴다.
  - 짧게 쓰되, 뚝뚝 끊긴 단문을 늘어놓지 말고 연결 어미로 잇는다.
- 주석에는 **왜**를 적는다. 무엇을 하는지는 코드와 이름으로 드러낸다.
  - 좋음: `# 검사는 장이 끝난 뒤라서 켜진 날 종가에는 실제로 살 수 없다.`
  - 피함: `# i를 1 늘린다.`
- 모듈·클래스·공개 함수 맨 위에 독스트링(Dart·TS는 `///` 문서 주석)을 둔다. 패키지별 역할은 각 `__init__.py` 독스트링에, 사람별 매수·매도 규칙은 각 매매법 파일의 모듈 독스트링에 원본을 둔다.
- 기획·결정 문서의 내용을 코드에 다시 옮겨 적지 않고, 출처만 짧게 남긴다: `(plan.md 8번)`, `(docs/screens/home.md 6-1)`, `(ADR-0003)`.
- 아직 안 만든 것은 `TODO` 대신 단계로 적는다: `4단계에서 채운다`. 할 일 목록의 원본은 `plan.md` 12번이다.
- 결정이 생기면 기획에서 정한 것이든 코드를 쓰다 정한 것이든 ADR을 쓰고, 문서에서는 그 ADR을 링크한다.

### 4-1. 코드를 바꾸면 설계 문서를 같이 고친다

코드를 바꾸면 그 코드를 설명하는 설계 문서를 **같은 작업, 같은 커밋 묶음** 안에서 고친다 (2026-12-29). 문서를 나중에 몰아서 고치지 않는다. 코드만 바뀌고 문서가 옛 모습으로 남으면, 문서를 믿고 읽은 사람이 틀린 판단을 한다.

- 설계 문서는 구조와 흐름을 설명하는 글이다: `server/docs/architecture.md`·`project.md`, 프로젝트별 README, `docs/screens/`, `docs/design/ui-concept.md`, 이 문서, `plan.md`, 운영 안내.
- 무엇을 바꾸면 어느 문서를 고치는지는 [CLAUDE.md의 표](../CLAUDE.md#개발하면서-설계-문서를-같이-고친다)에 있다.
- 새로 정한 것은 ADR로 남기고, 설계 문서에는 지금의 모습만 적고 ADR을 링크한다. 설계 문서에 결정의 이유를 길게 다시 쓰지 않는다.
- 이미 있는 결정을 바꾸면 옛 ADR을 고치지 않고 새 ADR을 쓴 뒤, 옛 ADR의 상태 줄에 "ADR-00NN으로 바뀜"을 적는다.
- 같은 내용을 두 문서에 쓰지 않는다. 원본을 한 곳에 두고 나머지는 링크한다.
- 문서를 고칠 수 없으면(범위가 커서 따로 해야 하면) 어긋난 곳을 CLAUDE.md의 "지금 어긋나 있는 곳"에 적어 둔다. 적지 않고 넘어가지 않는다.
- 커밋 전에 스스로 묻는다: "이 변경을 모르는 사람이 문서만 읽고 지금 구조를 맞게 이해할 수 있는가."

### 4-2. 그림은 작게 나눈다

구조를 설명하는 그림(Mermaid)은 한 장에 다 넣지 않는다 (2026-12-29). 서버 구조의 계층 그림이 노드 50개를 넘으면서 선이 얽혀 읽을 수 없게 됐고, 그림 하나에 기능을 더할 때마다 더 나빠졌다.

- **전체 그림은 하나만, 계층끼리의 방향만 그린다.** 계층 하나가 노드 하나다. 파일 이름을 넣지 않는다.
- **자세한 것은 기능 묶음별 그림에 그린다.** 묶음 하나가 "엔드포인트나 명령 → 서비스 → 포트 → 구현체 → 도메인"을 한 장에 보여 준다. 서버는 회원, 종목·차트·조회 수, 매일 검사와 알림, 내 수치, 운영 기능으로 나눈다.
- **그림 하나에 노드는 15개까지.** 넘으면 묶음을 나눈다. 노드 이름표는 세 줄까지.
- **기능을 더하면 그 묶음의 그림에 더한다.** 맞는 묶음이 없으면 새 묶음 그림을 만든다. 전체 그림은 계층이 바뀔 때만 고친다.
- **한 묶음이 다른 묶음의 것을 쓰면** 선으로 잇지 않고 그림 아래에 글로 적는다 ("검사 전에 1-3의 `candle_service`로 일봉을 최신으로 만든다").
- **전체 목록은 그림이 아니라 표가 원본이다.** 포트와 구현체의 짝은 표에, 폴더는 README에 있다. 그림은 관계를 보여 주는 것이지 목록이 아니다.
- **시간 순서는 따로 그린다.** 의존 관계는 `flowchart`, 요청이나 배치의 흐름은 `sequenceDiagram`. 한 그림에 섞지 않는다.
- 그림 아래에는 그 그림에서 볼 것을 두세 줄로 적는다.
- 앱과 웹의 구조 그림도 같은 규칙을 따른다.

고친 뒤에는 그림의 모든 노드가 선에 이어져 있는지, 여닫는 짝이 맞는지 보고, 올린 뒤 GitHub에서 그려지는지 확인한다.

## 5. 커밋 메시지

```text
<범위>: <무엇을, 왜 — 한국어 한 줄>

- 바뀐 것 하나씩 (선택)
- 관련 ADR, 테스트 수 변화

Co-Authored-By: ... (AI 도구가 쓴 커밋만)
```

| 범위 | 언제 |
| --- | --- |
| `signal server` · `signal app` · `signal web` | 그 프로젝트 코드 |
| `signal` | signal 문서(기획·ADR·화면)나 여러 프로젝트에 걸친 것 |

- 첫 줄은 짧게, 마침표 없이. "수정", "작업" 같은 빈 말 대신 무엇이 되는지 적는다.
- 한 커밋에 한 가지. 포맷만 바꾼 것은 기능 변경과 섞지 않는다.

## 6. 브랜치

- 혼자 개발하는 동안은 `main`에 바로 커밋한다 (트렁크 기반). 서비스 사용자 수가 아니라 이 레포에 커밋하는 사람 수 이야기다.
- 대신 커밋 전에 [11번 확인 명령](#11-커밋-전-확인)이 모두 통과해야 한다.
- 버릴 수도 있는 실험은 `try/주제` 브랜치에서 하고, 남길 것만 `main`에 합친다.

## 7. API 계약

서버·앱·웹이 함께 쓰는 계약이라 한 가지로 통일한다. 자세한 이유는 [ADR-0009](adr/0009-api-contract.md).

| 항목 | 규칙 | 예 |
| --- | --- | --- |
| 엔드포인트 경로 | `/v1/` + 복수 명사, 여러 단어는 kebab-case | `/v1/symbols/{symbol}/chart`, `/v1/market/rankings` |
| JSON 필드·쿼리 이름 | `snake_case` | `processing_suspended`, `?market=KR` |
| 앱·웹 안에서 | API 클라이언트 파일 한 곳에서 언어 관례(camelCase)로 바꾼다 | `account_api.dart`의 `Member.processingSuspended` |
| 시각(언제 일어났나) | ISO 8601, 타임존 포함, 서버는 UTC로 저장·응답 | `2026-11-10T06:30:00Z` |
| 거래일(어느 장의 날인가) | `YYYY-MM-DD`, 시간 없음. 그 시장의 현지 날짜 | `"session_date": "2026-11-09"` |
| 종목 코드 | **항상 문자열** | `"005930"` (숫자로 바꾸면 앞의 0이 사라진다) |
| 시장 | `"KR"` · `"US"` | |
| 가격 | JSON 숫자 + 옆에 `currency` | `{"close": 198300, "currency": "KRW"}` |
| 비율 | 소수 (1 = 100%) | `0.021` = 2.1% |
| 오류 | 상태 코드 + `{"detail": "한국어 문장"}` (FastAPI 기본). 입력 칸마다 문장이 있으면 `problems: [{"key", "message"}]`를 더하고 detail은 첫 문장 (2026-11-20 수치 저장, ADR-0028) | 422 `{"detail": "최대 30개까지 담을 수 있습니다"}` |
| 남의 것 | 있는지 알리지 않고 404 | docs/screens/home.md 6-2 |
| 로그인 | 둘러보기 API(검색, 종목, 차트, 순위, 처리방침)는 로그인 없이. 회원의 것(즐겨찾기, 내 수치, 알림 설정, 내 정보)은 로그인 필요(401). 화면에서 버튼을 숨기는 것과 별개로 서버에서 막는다 | [ADR-0026](adr/0026-browse-without-login.md) |

### 7-1. 시각 주고받기 (앱·웹 ↔ 서버)

목적: **서비스하는 나라가 늘어나도 DB의 시각이 한 기준(UTC)으로 쌓이게** 한다. 앱·웹이 서버에 무언가를 만들거나 바꾸는 요청을 보낼 때 시각이 들어가면 아래 규칙을 따른다. 이유는 [ADR-0013](adr/0013-client-time-rules.md), 서버 쪽 규칙은 [12-3](#12-3-타입).

먼저 보내려는 값이 어떤 종류인지 구분한다.

| 무엇인가 | 예 | 보내는 형식 | 서버가 저장하는 형식 |
| --- | --- | --- | --- |
| **순간** — 한 번 일어난 일 | 수치를 바꾼 시각, 알림을 읽은 시각, 사용자가 고른 "이 시각에 한 번" | UTC ISO 8601, 끝에 `Z` — `"2026-11-10T07:00:00.000Z"` | `UtcDateTime` |
| **반복되는 현지 시각** — 규칙 | "매일 오전 8시에 요약 알림" | 시각과 IANA 시간대 이름 — `{"local_time": "08:00", "time_zone": "Asia/Seoul"}` | 받은 그대로. 실제로 보낼 순간은 서버가 그때그때 UTC로 계산 |
| **날짜** — 이름표 | 차트 기간 `2026-01-01`부터, 거래일 | `"YYYY-MM-DD"`, 누구의 날짜인지 필드 이름·문서에 적는다 (시장 날짜면 `session_date`) | `Date` |

규칙:

1. **순간은 UTC로 바꿔서 보낸다.** 오프셋 없는 현지 문자열(`"2026-11-10 16:00"`)을 보내지 않는다. 서버는 시간대 없는 시각을 422로 거부한다.
2. **받은 순간은 UTC로 들고 있다가 화면에 보일 때만 바꾼다.** 앱 상태에 둘 때도, 기기에 저장할 때도, 서버로 다시 보낼 때도 UTC를 유지한다.
3. **화면에는 기본적으로 기기 시간대로 표시한다.** 시장 규칙에 묶인 것(장 마감, 거래일)은 바꾸지 않고 그 시장 기준이라고 적는다: "11월 5일 장 마감 기준", "한국 시간 16:00".
4. **반복 규칙은 UTC로 바꾸지 않는다.** "매일 08:00 서울"을 UTC 23:00으로 바꿔 저장하면, 서머타임이 있는 나라의 사용자는 1년에 두 번 한 시간 어긋나고, 사용자가 나라를 옮기면 뜻이 바뀐다.
5. **시간대 이름은 IANA 이름**(`Asia/Seoul`, `America/New_York`)을 쓴다. `KST`, `+09:00` 같은 약어·오프셋은 시간대 이름으로 쓰지 않는다. 오프셋은 서머타임 때문에 바뀌고, 약어는 겹친다(`CST`는 미국 중부와 중국).
6. **변환은 API 클라이언트 파일 한 곳에서만** 한다 (7번 표 "앱·웹 안에서"와 같다). 화면 코드는 `DateTime`·`Date` 값만 다루고, 문자열로 바꾸는 일은 클라이언트가 한다.

언어별로 쓰는 API:

| | 보낼 때 (순간) | 받을 때 | 화면에 보일 때 | 기기 시간대 이름 |
| --- | --- | --- | --- | --- |
| Dart (앱) | `value.toUtc().toIso8601String()` | `DateTime.parse(text)` (`Z`가 있으면 `isUtc == true`) | `value.toLocal()` | Dart 기본 API는 `KST` 같은 약어만 준다. 필요해지면 패키지(`flutter_timezone` 등)를 고르고 ADR로 남긴다 |
| TypeScript (웹) | `value.toISOString()` | `new Date(text)` | `Intl.DateTimeFormat(locale, { timeZone })` | `Intl.DateTimeFormat().resolvedOptions().timeZone` |
| Python (서버) | 응답은 `UtcDateTime`·`to_utc()`를 거친 값 | 요청 스키마 `AwareDatetime` → `to_utc()`. 시간대 이름은 `zoneinfo.ZoneInfo(name)`로 검사, 없는 이름이면 422 | — | — |

서비스 국가가 늘어날 때를 대비해 정해 둔 것:

- 서버는 **회원 데이터에 서울을 가정하지 않는다.** 서울·뉴욕 시간대는 시장 규칙(장 마감, 거래일, 시장별 검사 시각)에만 쓴다.
- 회원별 시간대가 필요한 기능(반복 알림 시각, 하루 요약 등)이 처음 생기면 `members.time_zone`(`String(64)`, IANA 이름)을 추가한다. 가입할 때 기기 시간대로 채우고 설정에서 바꿀 수 있게 한다. 그전에는 만들지 않는다.
- 시간대와 언어·표기 형식(로케일)은 별개다. 한국어를 쓰는 사람이 뉴욕에 있을 수도 있으니 둘을 한 값으로 묶지 않는다.
- 클라이언트 테스트: 시각을 보내는 API 클라이언트 함수마다 "서울 시각을 넣으면 `Z`로 끝나는 UTC 문자열이 나간다"를 확인한다.

## 8. 용어집

화면·기획의 한국어 ↔ 코드·API의 영어. 새 용어는 여기 먼저 넣는다. 이유는 [ADR-0010](adr/0010-glossary.md).

| 한국어 | 영어 (코드·API) | 비고 |
| --- | --- | --- |
| 종목 | `symbol` | 코드(`005930`, `SOXL`) |
| 종목 목록 (종목 마스터) | `stock` (테이블 `stocks`) | 상장 종목 한 줄: 코드·이름·거래소. 상장 폐지는 `is_listed` 끔 ([ADR-0022](adr/0022-stock-list-and-alert-requests.md)) |
| 거래소 | `exchange` | `KOSPI`, `KOSDAQ`, `NYSE`, `NASDAQ` 등. 시장(`market`)보다 한 단계 아래 |
| 알림 요청 | `alert_request` (`AlertRequest`) | 종목 × 매매법 × 알릴 조건. 매일 검사는 이것만 본다 |
| 시장 | `market` | `KR`, `US` |
| 일봉 | `candle` (`interval` 1d) | 시가 `open`, 고가 `high`, 저가 `low`, 종가 `close`, 거래량 `volume` |
| 거래일 | `session_date` | |
| 끝난 봉 / 마감 전 봉 | `completed` / `forming` | |
| 매매법 | `method` | Python 클래스는 `TradingMethod` (언어의 method와 헷갈리지 않게). 지금 이름 `System`은 4단계에서 바꾼다 |
| 지표 | `indicator` | RSI, MACD, 일목 |
| 조건 | `condition` | 매수 쪽 `buy`, 매도 쪽 `sell` |
| 수치 / 기본값 | `params` (`parameter`) / `default` | 사용자가 바꾼 값만 `overrides` |
| 판정 | `evaluation` (`evaluate`) | |
| 켜짐 / 처음 켜짐 | `fired` / `newly_fired` | |
| 검사 | `check` | 매일 판정하고 알림까지 |
| 내 종목 / 담기 / 빼기 | `watchlist` / `add` / `remove` | 즐겨찾기와 같은 말. 화면에서는 "담기" |
| 적용 | `apply` | 담은 종목에 매매법을 붙임 |
| 알림 / 푸시 | `alert` / `push` | 알림을 보내는 쪽은 `Notifier` |
| 시장 순위 | `ranking` | `kind=volume` |
| 회원 | `member` | |
| 처리정지 / 탈퇴 | `suspension` (`processing_suspended`) / `withdraw` | 지우는 동작은 `erase` |
| 첫 실행 안내 | `intro` | |
| 개발용 미리보기 | `preview` | `SIGNAL_DEV_SHELL` |

### 설계 용어

문서·주석에서 구조를 설명할 때 쓰는 말이다. 화면 용어가 아니라서 위 표와 따로 둔다 ([ADR-0021](adr/0021-natural-korean-docs.md)).

| 쓰는 말 | 영어 | 뜻 (한 줄) | 쓰지 않는 말 |
| --- | --- | --- | --- |
| 외부 시스템, 외부 연동 | external system | 서버 밖에 있어 느리고, 실패하고, 바뀔 수 있는 것 (토스, 슬랙, 구글, DB) | 바깥 것, 바깥 |
| 인터페이스, 포트 | interface, port | 안쪽 코드가 외부 시스템에 바라는 기능만 적은 약속. Python은 `Protocol`, 위치는 `services/ports.py` | 모양 |
| 구현체, 어댑터 | implementation, adapter | 포트를 실제로 구현한 클래스 (`TossMarketData`). 위치는 `adapters/` | 구현 (클래스를 가리킬 때) |
| 의존성 주입 | dependency injection | 구현체를 안에서 만들지 않고 조립 지점(`create_app`, `cli`)에서 만들어 넘기는 것 | 바깥이 만들어 넘긴다 |
| 조립 지점 | composition root | 어떤 구현체를 쓸지 정해 연결하는 곳 (`create_app`, `cli`, `build_market_data`) | 고르는 곳 |
| 계층 | layer | `core → domain → services → api`처럼 역할로 나눈 코드 묶음 | 층 |
| 구조화된 데이터 | structured data | 문장이 아니라 필드로 나뉜 값 (`Evaluation`) | 구조 |
| 엔드포인트 | endpoint | 서버 API 하나를 가리키는 메서드 + 경로 (`GET /v1/symbols`) | 주소 (API를 가리킬 때. 서버 URL·DB 접속 주소·연락 주소는 그대로 "주소") |
| 라우트 주소 | route | 앱 화면 하나를 가리키는 go_router 경로 (`/home/stock/005930`). 원본은 `app/lib/app/router.dart` | 주소 (화면 이동을 가리킬 때) |

## 9. 테스트

- 이름은 **무엇을 보장하는지** 결과가 보이게 쓴다.
  - Python: 함수 이름은 영어 `test_무엇_조건_결과` (`test_korea_before_close_uses_previous_weekday`).
  - Dart·TS: 설명 문자열은 한국어 문장 (`'종목 상세로 바로 가도 탭이 남고, 뒤로 가면 홈이다'`).
- 외부 연동(시세, 슬랙, 구글, 서버 HTTP)은 가짜(mock)로 바꿔 넣는다. Python은 `httpx.MockTransport`, Dart는 `http`의 `MockClient`를 쓰고, 테스트에서는 외부 시스템을 실제로 호출하지 않는다.
- 테스트 수는 README에 숫자로 남긴다.

## 10. 로그·오류

- 로그와 오류 메시지에 **이메일, 토큰, 구글 사용자 번호를 남기지 않는다** ([accounts-privacy.md](../accounts-privacy.md)).
- 외부 시스템에서 난 예외는 `services/ports.py`의 예외(`MarketDataError`, `NotifyError`, `RepositoryConflict`)로 감싸서 던진다 (ADR-0002).
- 사용자에게 보이는 문구는 한국어 한 문장으로, 무엇을 하면 되는지까지 적는다. "오류가 발생했습니다"만 쓰지 않는다.
- 알림·화면 문구에 "사라", "추천", "기회"를 쓰지 않는다 (plan.md 10번).

## 11. 커밋 전 확인

명령은 Windows PowerShell과 Mac이 같다(공통). 각 폴더에서 실행한다.

```text
# server
uv run ruff format src tests scripts
uv run ruff check --fix src tests scripts
uv run pytest -q

# app
dart format lib test
flutter analyze
flutter test

# web
npm run format
npm run check
npm run typecheck
npm test
```

`ruff format`, `dart format`, `npm run format`은 파일을 고친다. 고친 뒤 다른 명령이 모두 통과하면 커밋한다.

올린 뒤에는 CI(`.github/workflows/ci.yml`)가 같은 검사를 파일을 고치지 않고 다시 돌리고, 의존성 취약점 검사(`pip-audit`, `npm audit`)를 더한다. 내보내기 전에 사람이 확인하는 것은 [release-checklist.md](release-checklist.md)에 있다.

## 12. DB

DB에 남는 이름과 구조는 파이썬 관례가 아니라 SQL 관례를 따르고, 이 규칙은 SQLAlchemy 설정으로 코드에서 적용한다. 이유는 [ADR-0011](adr/0011-db-conventions.md).

### 12-1. 이름

| 대상 | 규칙 | 예 |
| --- | --- | --- |
| 테이블 | `snake_case` **복수형** 명사. SQL 예약어(`user`, `order`, `group`, `key`)는 피한다 | `members`, `daily_candles`, `watchlist_items`, `method_settings` |
| 컬럼 | `snake_case`. 이름은 [용어집](#8-용어집)·API 필드와 같게 | `symbol`, `session_date`, `method` |
| 기본키 | `id` (자연키를 쓸 때는 12-2) | |
| 외래키 컬럼 | `가리키는_테이블의_단수_id` | `member_id` |
| 순간 | `..._at` | `created_at`, `fired_at` |
| 날짜 | `..._date` | `session_date` |
| 불리언 | 질문처럼 읽히게 (2번과 같음) | `processing_suspended`, `is_adjusted` |
| 연결 테이블 (다대다) | 두 테이블 이름을 `단수_복수`로. 연결 자체가 뜻이 있으면 그 이름 | 회원 × 종목은 `member_symbols`보다 뜻이 드러나는 `watchlist_items` |
| 테이블 클래스 (Python) | `단수형Row`, `adapters/db/tables.py` | `DailyCandleRow` → `daily_candles` |
| 제약·인덱스 | 규칙으로 자동 생성 (`core/database.py`의 `NAMING_CONVENTION`) | `pk_daily_candles`, `uq_members_provider_subject`, `fk_sessions_member_id_members`, `ix_sessions_member_id` |

컬럼 이름에서 더 지킬 것:

- 테이블 이름을 컬럼에 반복하지 않는다. `members.member_email`이 아니라 `members.email`. 외래키(`member_id`)만 예외다.
- 개수는 `..._count`, 단위가 있으면 이름에 넣는다: `horizon_days`, `price_limit_krw`. 단위 없는 비율은 `..._ratio`(1 = 100%, API 계약과 같음).
- 줄임말은 용어집에 있는 것만.

### 12-1-1. 제약·인덱스 이름과 만들기

| 종류 | 이름 | 언제 만드나 |
| --- | --- | --- |
| 기본키 `pk_테이블` | 자동 | 모든 테이블 |
| 외래키 `fk_테이블_컬럼_가리키는테이블` | 자동 | 다른 테이블의 행을 가리키는 컬럼마다 |
| 유일 `uq_테이블_컬럼들` | 자동 | 중복이 생기면 안 되는 조합마다 (`(member_id, symbol)`) |
| 인덱스 `ix_테이블_컬럼들` | 자동 | 외래키 컬럼, 그리고 `WHERE`·`ORDER BY`에 자주 쓰는 컬럼. 쓰지 않는 인덱스는 만들지 않는다 (쓰기가 느려진다) |
| 검사 `ck_테이블_이름` | **이름을 직접 준다** (`CheckConstraint("market in ('KR','US')", name="market")` → `ck_daily_candles_market`) | 정해진 값만 들어가야 하는 컬럼 |

- 기본키·유일 제약이 이미 그 컬럼들로 시작하면 같은 인덱스를 또 만들지 않는다. 그 인덱스의 앞쪽 컬럼만으로도 찾을 수 있기 때문이다.
- 복합 인덱스는 **같다(`=`)로 찾는 컬럼을 앞에, 범위(`>`, `BETWEEN`)나 정렬 컬럼을 뒤에** 둔다. `daily_candles`의 `(stock_id, session_date)`는 "이 종목의 이 기간"으로 찾으므로 이 순서다.
- 이름은 63자를 넘기지 않는다 (PostgreSQL 63자, MySQL 64자 한도). 넘으면 인덱스·제약에 `name=`을 직접 준다.

### 12-2. 키

- **회원과 묶인 데이터**(회원, 즐겨찾기, 수치, 기기, 알림 기록): 기본키는 `id`(UUID 문자열 36자). 중복을 막을 자연스러운 조합은 유일 제약으로 따로 건다 (예: `watchlist_items`의 `(member_id, symbol)`).
- **회원과 상관없고 자연키가 분명한 데이터**(시세): 자연키를 기본키로 쓴다. `daily_candles`는 `(stock_id, session_date)`. 종목은 티커가 바뀔 수 있어 `symbol`이 아니라 `stocks.id`로 가리킨다 ([ADR-0023](adr/0023-daily-candles-and-backfill.md)). 같은 날 봉을 다시 받으면 이 키로 덮어쓴다(upsert). 분봉·초봉은 이 테이블에 넣지 않는다. 시각(UTC) 기준이라 키가 다르고 양이 수만 배라서, 실시간을 만들 때 시계열 저장소를 따로 정한다 ([ADR-0015](adr/0015-realtime-readiness.md)).
- **기록이 계속 쌓이기만 하는 데이터**(접속기록): 정수 자동 증가 `id`.
- 외래키는 선언한다. 회원을 지우는 일은 `erase()` 한 곳에서 명시적으로 한다 (cascade에만 맡기지 않는다).

### 12-3. 타입

| 값 | 타입 | 이유 |
| --- | --- | --- |
| 순간 | `UtcDateTime` (아래), UTC로 저장 | API 계약(7번)과 같다. SQLite·MySQL은 `DateTime(timezone=True)`를 줘도 시간대를 저장하지 않는다 |
| 날짜 | `Date` | 거래일 |
| 가격 | `Numeric(20, 6)` | 실수 오차 없이 저장. 지표 계산은 도메인에서 `float`로 |
| 거래량 | `BigInteger` | |
| 정해진 값 몇 개 (`KR`·`US`, `buy`·`sell`) | 짧은 `String` + `CHECK` 제약 | DB 전용 ENUM 타입은 SQLite·MySQL마다 달라서 쓰지 않는다 |
| 사용자가 바꾼 수치처럼 구조가 매매법마다 다른 값 | `JSON` | 매매법이 선언한 수치만 저장한다 (plan.md 8번) |
| 종목 코드 | `String(32)` | 숫자로 바꾸지 않는다 |
| 비율 | `Numeric(10, 6)` | 1 = 100% |
| 정수 개수 | `Integer` | 기록이 쌓이는 테이블의 `id`도 `Integer` 자동 증가 |
| 긴 글 | `Text` | 길이 제한이 없는 것만. 나머지는 길이를 정한 `String` |

**`UtcDateTime`** (`core/database.py`): SQLAlchemy `TypeDecorator`로 만든 컬럼 타입이다. 저장할 때 시간대 없는 값(naive datetime)이 오면 오류를 내고, 시간대가 있으면 UTC로 바꿔 저장하며, 읽을 때는 UTC 시간대를 붙여 돌려준다. SQLite·MySQL의 날짜 타입은 시간대를 버리기 때문에 이 타입 하나에서 막는다. MySQL에서는 `DATETIME(6)`(마이크로초까지)으로 만든다. 2026-11-10에 만들었고 새 테이블부터 쓴다.

시간 다루기 규칙: **들어오는 순간(시각)은 모두 들어오는 자리에서 UTC로 바꾸고, UTC로 저장한다** ([ADR-0012](adr/0012-utc-everywhere.md)).

| 들어오는 곳 | 하는 일 | 코드 |
| --- | --- | --- |
| 외부 시스템 (토스, 구글, 나중에 KIS) | 받은 시각을 `to_utc()`로 바꾼다. 시간대가 없으면 그 출처의 예외(`MarketDataError` 등)를 던진다 | `adapters/market_data/toss.py`의 `parse_candles` |
| API 요청 (앱·웹이 보낸 시각) | 요청 스키마의 시각 필드는 Pydantic `AwareDatetime`(시간대 없으면 422)으로 받고 `to_utc()`로 바꾼다 | `api/v1/schemas.py` (시각을 받는 요청이 생길 때) |
| 서버가 만드는 "지금" | `datetime.now(UTC)` 또는 `now_utc()` | `core/clock.py` |
| DB 쓰기 | `UtcDateTime` 컬럼이 마지막으로 막는다 | `core/database.py` |
| API 응답 (나가는 시각) | 응답 스키마의 순간 필드는 `UtcInstant` 타입으로 둔다. 만들 때 UTC로 바꾸고 시간대가 없으면 오류, 내보낼 때 `...Z`. 서울 시각으로 계산한 값(`next_run`)도 그대로 넣으면 UTC로 나간다 | `api/v1/schemas.py`의 `UtcInstant` (2026-11-10, `GET /`의 `next_run`이 `+09:00`으로 나가던 것을 고침) |

- 코드에서 **시간대 없는 datetime을 만들지 않는다.** ruff `DTZ` 규칙이 `datetime.now()`, `utcnow()`, `date.today()` 같은 것을 잡는다. 서버 컴퓨터의 시간대 설정에 따라 결과가 달라지면 안 된다.
- 장 마감·거래일·알림 시각처럼 **시장 규칙**을 계산할 때만 그 시장 시간대(`SEOUL`, `NEW_YORK`)로 바꿔 본다 (`domain/checking/market.py`). 계산 결과를 저장할 때는 다시 UTC다.
- 앱·웹이 시각을 보내고 받는 규칙은 [7-1](#7-1-시각-주고받기-앱웹--서버)에 있다.

다음 두 가지는 "순간"이 아니라서 UTC로 바꾸지 않는다.

| 값 | 저장 | 이유 |
| --- | --- | --- |
| 거래일 `session_date` | `Date`, 그 시장의 현지 날짜 | "11월 10일 한국 장"이라는 이름표다. UTC로 바꾸면 한국 장 11월 10일 00:00+09:00이 11월 9일 15:00Z가 되어 날짜가 하루 틀린다. 순간(봉 시각)은 UTC로 저장하고 거래일은 거기서 계산한 날짜를 따로 둔다 |
| 매일 정해진 시각 (검사 07:10 `CHECK_AT`, 나중에 회원별 알림 시각) | 시각 + 시간대 이름 (`Asia/Seoul`) | "매일 한국 시간 16시"라는 규칙이지 한 번의 순간이 아니다. 시장 마감에 맞춘 시각을 UTC로 고정하면, 서머타임이 있는 시장(뉴욕)은 1년에 두 번 한 시간씩 마감과 어긋난다. API로는 `LocalSchedule` `{"local_time": "07:10", "time_zone": "Asia/Seoul"}`로 보낸다 (`GET /`의 `run_at`) |

문자열 길이는 같은 종류끼리 같게 둔다.

| 종류 | 길이 | 예 |
| --- | --- | --- |
| UUID | `String(36)` | `members.id`, `member_id` |
| 해시 (SHA-256 16진수) | `String(64)` | `sessions.token_hash` |
| 이메일 | `String(320)` | RFC 상한 |
| 통화 | `String(3)` | `KRW`, `USD` (ISO 4217) |
| 시장 | `String(2)` | `KR`, `US` |
| 짧은 코드·이름 (공급자, 매매법 키, 조건 키) | `String(32)` | `google`, `fujimoto`, `rsi_oversold` |
| 외부 식별자 (구글 사용자 번호, 푸시 토큰) | `String(255)` | 길이를 외부 시스템이 정함 |

- 모든 컬럼은 기본적으로 `NOT NULL`이다. 비어도 되는 컬럼만 `nullable=True`를 적는다.
- 회원과 묶인 테이블에는 `created_at`, 고칠 수 있는 행에는 `updated_at`을 둔다.
- 기본값은 **값을 정하는 규칙이 있는 곳 한 군데**에 둔다. 시각(`created_at`)과 UUID는 파이썬 코드가 넣는다(테스트가 시각을 정할 수 있게). DB `server_default`는 새 컬럼을 기존 행에 채울 때처럼 마이그레이션에 필요할 때만 쓴다.
- 매매법 수치의 기본값은 DB에 넣지 않는다. 코드(매매법 파일)가 선언하고 DB에는 사용자가 바꾼 값만 둔다 (plan.md 8번).

### 12-4. 마이그레이션

- 테이블을 바꾸는 일은 Alembic 마이그레이션 파일(`server/migrations/versions/`)로만 한다. 서버와 CLI는 테이블을 만들지 않는다 (2026-11-18 `create_all` 걷어 냄, ADR-0002).
- 마이그레이션은 배포의 한 단계로 **한 번만** 돌린다. 서버·CLI는 시작할 때 버전이 head인지 확인만 하고, 다르면 시작하지 않는다 (fail fast, `adapters/db/schema.py`). 서버가 켜질 때 자동으로 돌리지 않는다: 여러 대가 동시에 돌리면 겹치고, 실패하면 반쯤 바뀐 DB 위에 서버가 뜬다.
- 마이그레이션 → 새 서버 순서라 잠깐 옛 서버가 새 DB 위에서 돈다. 그래서 마이그레이션은 옛 코드와 새 코드가 둘 다 돌 수 있게 쓴다.
- DB 주소는 `.env`의 `SIGNAL_DATABASE_URL` 하나다. `alembic.ini`에 적지 않는다 (`migrations/env.py`가 읽는다).
- 테스트는 빠르게 돌려고 `create_tables()`(`create_all`)로 SQLite 메모리 DB를 만든다. 대신 `tests/test_migrations.py`가 `upgrade head` 결과와 `Base.metadata`가 같은지 본다. 마이그레이션을 빠뜨리면 이 테스트가 실패한다.
- autogenerate로 만든 파일은 초안이다. 읽고 고친 뒤 커밋한다. 이미 행이 있는 테이블에 `NOT NULL` 컬럼을 넣을 때는 NULL 허용으로 추가 → 값 채우기 → `NOT NULL`로 바꾸기 순서로 나눈다 (MySQL은 기본값 없이도 성공하고 빈 값을 채워 버린다).
- 커스텀 컬럼 타입(`UtcDateTime`)은 `env.py`의 `render_item`이 import와 함께 적는다. 새 커스텀 타입을 만들면 여기에 더한다.
- 한 번 적용한 마이그레이션 파일은 고치지 않는다. 고칠 게 생기면 새 파일을 만든다.
- 마이그레이션 메시지는 영어 짧은 문장: `create daily_candles`, `add updated_at to members`.
- 테이블을 바꾸는 커밋에는 마이그레이션 파일을 같이 넣는다.

### 12-5. 개인정보

- 회원과 묶인 테이블을 새로 만들면 [accounts-privacy.md](../accounts-privacy.md)와 처리방침의 "수집하는 항목"에 넣고, `erase()`에서 그 회원의 행을 지운다 (plan.md 9번 "탈퇴하면 그 회원의 행을 모두 지운다").
- 로그와 마찬가지로 토큰은 원문 대신 해시를 저장한다 (`sessions.token_hash`).

### 12-6. 지금 테이블과 다른 점

2026-11-10 기준 이미 있는 테이블은 이 규칙과 세 군데가 다르다. 첫 마이그레이션(`create initial tables`, 2026-11-18)은 지금 테이블을 그대로 옮겼고, 아래 세 가지는 다음 마이그레이션들로 하나씩 맞춘다 (`daily_candles` 전에).

| 다른 점 | 지금 | 맞출 형태 |
| --- | --- | --- |
| 순간 컬럼 | `VARCHAR(40)` 문자열, UTC `...Z` 형식 (`created_at`, `age_affirmed_at`, `access_logs.at`) | `UtcDateTime`. `access_logs.at`은 `logged_at`으로 |
| 외래키 | `sessions.member_id`, `access_logs.member_id`에 선언 없음 | `sessions`는 외래키 선언. `access_logs`는 탈퇴 뒤에도 남기는 기록이라 `member_id`를 `nullable`로 바꾸고 빈 문자열 대신 `NULL` |
| 제약 이름 | 옛 `signal.db`는 이름 없음 | `NAMING_CONVENTION` 이름. 2026-11-10 MySQL로 옮기며 새로 만든 개발 DB는 이미 이 이름이다 (ADR-0017) |

