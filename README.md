# signal

**내가 고른 매매법의 조건에 종목이 닿으면 알려 주는 주식 알림 서비스.** 주문은 내지 않는다.

![왼쪽은 앱에 들어가는 차트 코드로 그린 일봉 차트, 오른쪽은 판정 코드가 만든 알림 문구](docs/img/chart-alert.png)

*앱의 차트 코드로 그린 일봉과, 서버의 판정 코드가 만든 알림 문구를 나란히 놓았다. 종목과 시세는 가상의 예시 데이터다.*

## 왜 만드나

주식을 살 때마다 기준이 달랐다. 어느 날은 RSI를 보고, 어느 날은 느낌으로 샀다. 알려진 매매법 하나를 기준으로 삼으려 해도, 종목마다 매일 차트를 열어 조건을 확인하는 일은 며칠만 빼먹어도 켜진 날을 놓친다.

signal은 그 확인을 대신한다. 조건과 수치는 사용자가 고르고, signal은 조건이 켜졌다는 사실만 전한다. 종목을 사라고 권하거나 수익을 약속하지 않는다. 자세한 기획은 [plan.md](plan.md)에 있다.

## 지금 어디까지 됐나

개발 중이고 아직 배포하지 않았다. 매일 검사와 슬랙 알림은 서버에서 끝까지 이어지지만, **회원이 직접 종목을 담아 자기 수치로 알림을 받는 흐름은 아직 없다.**

| 기능 | 상태 |
| --- | --- |
| 매일 일봉 검사 → 조건이 처음 켜진 날 슬랙 알림 | 됨 (정해 둔 종목, 모두 같은 기본 수치) |
| 종목 검색, 종목 상세와 일봉 차트 (3개월·1년·5년) | 됨 (서버 API, 앱) |
| 매매법의 기본 수치 보기, 내 수치와 알림 조건 저장 | 됨 (서버 API, 앱). 매일 검사에는 아직 쓰지 않는다 |
| 구글 가입·로그인 | 됨 (서버, 웹). 앱은 아직 |
| 개인정보 열람·정정·처리정지·탈퇴 | 됨 |
| 이용약관과 가입할 때의 동의 기록 | 됨 (본문은 초안. 법률 검토 전, [ADR-0041](docs/adr/0041-terms-of-service.md)) |
| 오픈소스 라이선스 화면 | 됨 (앱, 웹. 목록은 빌드할 때 만든다, [ADR-0043](docs/adr/0043-open-source-licenses.md)) |
| 차트 위에 지표와 조건이 켜진 날 표시 | 아직 |
| 종목 담기, 매매법 적용, 회원별 검사 | 아직 |
| 휴대폰 푸시 알림 | 아직 (지금은 슬랙) |
| 지표를 AND·OR·NOT으로 엮는 사용자 지정 매매법 | 설계만 ([ADR-0029](docs/adr/0029-presets-and-custom-methods.md)) |

조사한 매매법은 41개이고, 판정까지 구현한 것은 후지모토 시게루 방식(RSI·MACD·일목) 하나다. 한 방법으로 끝까지 이어 본 뒤에 늘린다.

지금 쓰는 토스증권 시세는 본인 계좌 용도로만 쓸 수 있다. 그래서 다른 사람에게 열기 전에 재배포가 허용된 출처로 바꾼다 ([ADR-0001](docs/adr/0001-market-data-source.md)).

## 구조

```mermaid
flowchart LR
    S["스케줄러<br/>매일 07:10"] --> B["검사 배치"]
    T["시세 API"] --> B
    B -->|"실행 기록 + 알림을<br/>한 트랜잭션에"| DB[("MySQL")]
    DB --> R["릴레이"] --> K[["Kafka"]] --> C["소비자"] --> SL["슬랙"]
    C -.->|"보낸 시각 기록"| DB
    APP["앱 (Flutter)"] --> API["API 서버 (FastAPI)"]
    WEB["웹 (TypeScript)"] --> API
    API --> DB
    API -->|"조회 수"| RD[("Redis")]
```

| 폴더 | 하는 일 | 쓰는 것 |
| --- | --- | --- |
| [server](server/README.md) | API, 매일 검사, 알림, 회원 | Python, FastAPI, SQLAlchemy, Alembic, MySQL, Kafka, Redis |
| [app](app/README.md) | 아이폰·안드로이드 앱 | Flutter, Lightweight Charts(WebView) |
| [web](web/README.md) | 로그인과 개인정보 화면 | React, TypeScript, Vite |

서버와 앱은 계층을 나누고 외부 연동을 포트·어댑터로 분리했다. 계층 사이의 import 규칙은 테스트가 허용 목록으로 검사한다.

## 고민한 것들

**알림이 빠지거나 두 번 가지 않게.** 처음에는 API 서버 안에서 검사를 돌렸다. 서버가 두 대가 되면 알림도 두 번 가는 구조였다. 그래서 검사를 배치로 떼어 내고, 같은 시장·거래일은 DB 유일 제약으로 한 번만 시작하게 했다. 알림은 Outbox에 저장한 뒤 Kafka로 보낸다. 슬랙에 보낸 직후 기록하기 전에 죽는 경우에는 한 번 더 갈 수 있다. ([ADR-0019](docs/adr/0019-batch-outbox-kafka.md))

**과거 시세가 바뀌는 문제.** 액면분할이나 배당이 있으면 수정주가가 과거까지 통째로 바뀐다. 매일 받는 구간을 저장된 마지막 날과 하루 겹치게 하고, 그날 종가가 다르면 옛 기준의 과거를 지우고 다시 채운다. ([ADR-0023](docs/adr/0023-daily-candles-and-backfill.md))

**시세 출처를 바꿀 수 있게.** 약관 때문에 출처를 반드시 한 번은 바꿔야 한다. 서비스 코드는 시세 인터페이스만 알고, 출처별 코드는 어댑터 한 곳에 모았다. ([ADR-0016](docs/adr/0016-market-data-adapters.md))

**수치는 바꾼 값만 저장.** 기본값은 코드에 선언하고 회원이 바꾼 값만 DB에 둔다. 앱은 서버가 준 선언으로 입력 칸을 그린다. ([ADR-0028](docs/adr/0028-member-settings-one-table.md))

나머지 결정은 [docs/adr](docs/adr/)에 43건으로 남겨 두었다.

## 확인한 것

2026년 11월, 개발용 컴퓨터의 MySQL·Kafka에서 슬랙 대신 받은 글을 세는 로컬 웹훅으로 확인했다. 운영 환경에서 잰 값이 아니다.

| 상황 | 결과 |
| --- | --- |
| 알림 20건, 릴레이 2개와 소비자 2개를 각각 동시에 실행 | 20건 모두 한 번씩 도착 |
| 이미 보낸 20건을 Kafka에서 다시 읽게 함 | 추가로 간 알림 0건 |
| Kafka를 끈 채 릴레이 실행 | 알림이 DB에 남았고, 다시 켠 뒤 전송됨 |
| 소비자를 껐다 켠 뒤 첫 메시지까지 | 45초 → 1초 (종료할 때 소비자 그룹에서 나가게 고침) |

자동 테스트는 서버 319개(MySQL·Redis가 있어야 도는 25개 포함), 앱 98개, 웹 19개다.

## 실행

Docker, [uv](https://docs.astral.sh/uv/), Node.js, Flutter가 필요하다. 시세와 슬랙, 구글 로그인을 쓰려면 각자 발급받은 키를 `.env`에 넣어야 한다. 키 종류와 자세한 명령은 [server/README.md](server/README.md)에 있다.

먼저 `server/.env.example`을 `server/.env`로 복사한다. 명령은 Windows PowerShell과 Mac이 같다.

```text
# 서버 (http://127.0.0.1:8010)
cd server
docker compose up -d
uv run alembic upgrade head
uv run signal

# 웹 (http://127.0.0.1:5173) — 다른 터미널
cd web
npm install
npm run dev

# 앱 — 다른 터미널, 기기나 에뮬레이터를 연결한 뒤
cd app
flutter run
```

매일 검사(`uv run signal --schedule`)와 알림 전송(`uv run signal --consume`)은 각각 다른 터미널에서 띄운다.

테스트는 `server`에서 `uv run pytest`, `app`에서 `flutter test`로 돌린다.

## AI 도구 사용

설계 검토, 코드 작성, 문서 초안까지 Claude Code를 폭넓게 썼다. AI 도구가 함께 쓴 커밋에는 `Co-Authored-By`를 남긴다.

## 문서

| 문서 | 내용 |
| --- | --- |
| [plan.md](plan.md) | 기획, 요구사항, 위험, 만드는 순서 |
| [docs/adr](docs/adr/) | 결정 기록 43건 |
| [server/docs/architecture.md](server/docs/architecture.md) | 서버 구조와 흐름 |
| [server/docs/project.md](server/docs/project.md) | 서버 패키지와 매매법 묶음 |
| [docs/screens](docs/screens/home.md) | 화면 기획: 홈, 검색·종목 상세 |
| [docs/design](docs/design/ui-concept.md) | UI 컨셉, 색, 아이콘 |
| [docs/conventions.md](docs/conventions.md) | 이름, API 계약, 용어, 커밋 전 확인 |
| [accounts-privacy.md](accounts-privacy.md) | 회원 정보를 다룰 때 지킬 조건 |
| [docs/release-checklist.md](docs/release-checklist.md) | 출시 전 수동 점검표 |
| [docs/runbook.md](docs/runbook.md) | 운영 안내: 증상별 조치 (초안) |
| [docs/design-changes-2026-12-29.md](docs/design-changes-2026-12-29.md) | 2026-12-29에 바뀌거나 더해진 설계 모음 (ADR-0033~0043) |
| [docs/dev-checklist](docs/dev-checklist/README.md) | 앱·웹 개발 점검 목록 (보편적인 기준)과 묶음별 상세 |
