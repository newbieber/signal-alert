# ADR-0002: 서버 구조 — 계층형을 유지하고 바깥 것은 모양(Protocol)으로 통일

> (선택) English one-liner:

- 상태: 결정됨
- 날짜: 2026-11-05
- 관련: [plan.md](../../plan.md) 12번 만드는 순서, [ADR-0001](0001-market-data-source.md), [server/README.md](../../server/README.md) 폴더 표

## 맥락

서버는 `core → domain → repositories → services → api` 다섯 층이다. plan.md 12번의 순서 1~6(일봉 저장, 사람별 수치, 즐겨찾기, 사람별 검사, 차트, 푸시)을 올리기 전에 구조를 정해야 했다. 2026-11-05에 코드를 읽고 찾은 걸림돌은 여섯이다.

1. 판정 결과가 글이었다. `alerts_for`가 RSI 30, MACD 12·26·9를 코드에 박고 한국어 문장을 돌려줬다. 사람마다 다른 수치, 조건별 켜기·끄기, 차트의 "과거에 켜진 날", "처음 켜진 날만 알림"은 모두 구조화된 결과가 있어야 한다.
2. 모양이 있는 곳과 없는 곳이 섞여 있었다. 시세는 Protocol이 있었지만 슬랙은 함수를 직접 불렀고, 회원 서비스는 SQLAlchemy 구현 클래스와 세션을 직접 들고 commit했다. `IdentitySource`는 domain에, `MarketDataSource`는 repositories에 있었다.
3. 동기와 비동기가 섞여 있었다. 토스·슬랙은 urllib 동기 호출을 스레드로 감쌌고, 구글은 httpx 비동기였다.
4. Taskiq가 제 역할이 없었다. `InMemoryBroker(await_inplace=True)`라서 `.kiq()`는 같은 프로세스의 함수 호출과 같다. 설정은 모듈 전역 변수 세 개로 넘겼다.
5. 테이블 변경 수단이 없었다. `create_all`만 있고 마이그레이션 도구가 없다. 테이블이 다섯 개 늘어날 예정이다.
6. 문서와 코드가 달랐다. compose.yaml과 `.env.example`은 MySQL인데 코드는 SQLite만 썼다. `domain/models.py`, `domain/exceptions.py`는 아무도 쓰지 않았다.

## 선택지

| | 틀 | 통용 이름 | 한 줄 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- | --- | --- |
| A | **층 구조 유지 + 모양 보강** | Layered Architecture + Repository 패턴 | 다섯 층을 두고, 바깥 것은 전부 Protocol로 통일 | 변경 최소. 기능 개발로 바로 감 | 층 이름이 역할을 다 설명하지 못함. `repositories`에 KIS·FCM도 들어감 |
| B | 포트·어댑터 | Hexagonal, Ports and Adapters. 변형은 Clean, Onion | 안쪽이 모양(포트)을 선언하고 바깥 어댑터가 구현 | 의존 방향이 폴더 이름에 드러남 | 지금 코드와 실질 차이가 작고 이름·위치만 바뀜 |
| C | 기능별 모듈 | Vertical Slice, Modular Monolith, Package by Feature | accounts·market·methods·watchlist·alerts 폴더마다 자기 도메인·저장소·라우터 | plan 요구사항 1~4와 폴더가 1:1 | 매일 검사가 다섯 모듈을 다 읽어 경계가 흐림. 지금 규모에 이르다 |

어느 틀을 골라도 걸림돌 1(판정 결과의 구조화)은 피할 수 없다. 선택지가 아니라 전제다.

## 결정

A. 다섯 층을 유지하고, 다음 네 가지를 한다. 1~3은 2026-11-05에 했다.

1. **판정 결과는 구조다.** `domain/checking/system.py`의 `System`이 바꿀 수 있는 수치(`Parameter`)와 조건(`Condition`)을 선언하고, `evaluate(symbol, candles, overrides)`가 `Evaluation`(조건별 `ConditionResult`: 키, 매수·매도, 켜짐, 값, 계산 불가 이유)을 돌려준다. 글은 `domain/checking/report.py`가 만든다. 사용자가 바꾼 수치는 `overrides`로 들어가고 기본값 위에 덮인다.
2. **바깥 것의 모양은 `repositories/base.py` 한 곳에 둔다.** (2026-11-10 위치 변경: `services/ports.py`, 구현은 `adapters/` — [ADR-0020](0020-adapters-and-ports.md)) `SymbolRepository`, `AccountRepository`(commit·rollback 포함), `IdentitySource`, `MarketDataSource`, `Notifier`. 예외도 `RepositoryConflict`, `MarketDataError`, `NotifyError` 셋으로 올라온다. services는 이 모양만 import한다. 어느 구현을 쓸지는 `create_app`과 `cli`에서 한 번 고른다. 테스트가 services의 import 줄을 검사한다.
3. **바깥 HTTP 호출은 httpx 비동기로 통일한다.** 토스·슬랙을 바꿨다. 스레드로 감싸던 코드가 사라져 `run_once`가 async다. 구현 클래스는 `http: httpx.AsyncClient | None`을 받아 테스트가 `MockTransport`를 넣는다.
4. **candles 테이블을 만들기 전에 Alembic을 넣는다.** plan.md 12번 1단계의 첫 일로 한다. 그때 `create_all`을 걷어내고, 기존 `signal.db`는 `stamp head`로 맞춘다.

## 이유

그림과 다섯 가지 이유는 [server/docs/architecture.md](../../server/docs/architecture.md) 4절에 있다. 요약하면 이렇다. 방향이 이미 맞아 B는 이름만 바뀐다. plan 12번 여섯 단계 모두 domain·services의 모양이 바뀌지 않는다. `create_app` 인자 세 개로 바깥을 다 가짜로 바꿀 수 있다. 혼자 쓰는 첫 버전이라 이력서 숫자는 기능에서 나온다. B나 C로 가는 길은 이동이지 재작성이 아니다.

> 내 말로 다시 쓰기. 위 문서를 읽고 "왜 Hexagonal을 안 썼나"에 답하는 두 문장을 여기 적는다.
>

## 트레이드오프

### 얻는 것

>

### 잃는 것

>

## 다시 볼 때

- **작업 실행(Taskiq).** 지금은 함수 호출과 같다. 상황형 질문: 07:10 검사가 KIS 타임아웃으로 종목마다 30초씩 걸릴 때 `GET /v1/accounts/me`가 같이 늦어지는가? 그 답이 "실제 브로커 + 워커 분리", "Taskiq 제거", "OS 스케줄러가 `--once` 호출" 중 하나를 고르는 근거다. plan.md 12번 4단계(사람별 검사) 전에 정한다. → 2026-11-10 정함: 배치 분리 + `check_runs` + Outbox + Kafka ([ADR-0019](0019-batch-outbox-kafka.md)).
- **저장.** SQLite 유지 + compose의 MySQL 제거, 또는 MySQL로 맞춤. Alembic을 넣을 때(12번 1단계) 같이 정한다. → 2026-11-10 개발 DB는 MySQL로 정함 ([ADR-0017](0017-mysql-for-development.md)).
- **C로 갈 때.** 기능이 쌓여 "이 폴더만 보면 이 기능이 다 보인다"가 필요해질 때. 그때 이 ADR을 대체하는 새 ADR을 쓴다.
- `check_service.execute_check`는 아직 `SqlAlchemySymbolRepository`를 직접 만든다. 세션을 요청마다 열어야 해서다. 사람별 검사로 바꿀 때 같이 본다.
