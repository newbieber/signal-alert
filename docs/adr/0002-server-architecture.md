# ADR-0002: 서버 구조 — 계층형을 유지하고 외부 연동은 인터페이스(Protocol)로 통일

> (선택) English one-liner:

- 상태: 결정됨. 2026-11-10 [ADR-0020](0020-adapters-and-ports.md)에서 폴더 이름을 B(포트·어댑터) 쪽으로 바꿨다. 계층 구조와 의존 방향은 그대로라서, 지금 구조는 "계층형 + 포트·어댑터"다
- 날짜: 2026-11-05
- 관련: [plan.md](../../plan.md) 12번 만드는 순서, [ADR-0001](0001-market-data-source.md), [server/README.md](../../server/README.md) 폴더 표

## 맥락

서버는 `core → domain → repositories → services → api` 다섯 계층으로 나뉜다. plan.md 12번의 순서 1~6(일봉 저장, 사람별 수치, 즐겨찾기, 사람별 검사, 차트, 푸시)을 쌓기 전에 구조부터 정해야 했다. 2026-11-05에 코드를 읽어 보니 걸림돌이 여섯 가지 있었다.

1. 판정 결과가 문장이었다. `alerts_for`가 RSI 30, MACD 12·26·9를 코드에 하드코딩하고 한국어 문장을 돌려줬다. 사람마다 다른 수치, 조건별 켜기·끄기, 차트의 "과거에 켜진 날", "처음 켜진 날만 알림"을 하려면 모두 판정 결과가 구조화된 데이터여야 한다.
2. 인터페이스를 둔 곳과 두지 않은 곳이 섞여 있었다. 시세는 Protocol이 있었지만 슬랙은 함수를 직접 불렀고, 회원 서비스는 SQLAlchemy 구현체와 세션을 직접 들고 commit했다. 인터페이스 위치도 `IdentitySource`는 domain에, `MarketDataSource`는 repositories에 있어 제각각이었다.
3. 동기와 비동기가 섞여 있었다. 토스·슬랙은 urllib 동기 호출을 스레드로 감쌌고, 구글은 httpx 비동기였다.
4. Taskiq가 제 역할을 하지 못했다. `InMemoryBroker(await_inplace=True)`라서 `.kiq()`를 불러도 같은 프로세스 안의 함수 호출과 다를 바 없다. 설정은 모듈 전역 변수 세 개로 넘겼다.
5. 테이블을 바꿀 수단이 없었다. `create_all`만 있고 마이그레이션 도구가 없는데, 앞으로 테이블이 다섯 개 늘어난다.
6. 문서와 코드가 달랐다. compose.yaml과 `.env.example`은 MySQL인데 코드는 SQLite만 썼다. `domain/models.py`, `domain/exceptions.py`는 아무도 쓰지 않았다.

## 선택지

| | 틀 | 통용 이름 | 한 줄 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- | --- | --- |
| A | **계층 구조 유지 + 인터페이스 보강** | Layered Architecture + Repository 패턴 | 다섯 계층을 두고, 외부 연동은 전부 Protocol로 통일 | 변경 최소. 기능 개발로 바로 감 | 계층 이름이 역할을 다 설명하지 못함. `repositories`에 KIS·FCM도 들어감 |
| B | 포트·어댑터 | Hexagonal, Ports and Adapters. 변형은 Clean, Onion | 안쪽 코드가 포트(인터페이스)를 선언하고 어댑터가 구현 | 의존 방향이 폴더 이름에 드러남 | 지금 코드와 실질 차이가 작고 이름·위치만 바뀜 |
| C | 기능별 모듈 | Vertical Slice, Modular Monolith, Package by Feature | accounts·market·methods·watchlist·alerts 폴더마다 자기 도메인·저장소·라우터 | plan 요구사항 1~4와 폴더가 1:1 | 매일 검사가 다섯 모듈을 다 읽어 경계가 흐림. 지금 규모에 이르다 |

어느 틀을 골라도 걸림돌 1(판정 결과의 구조화)은 해결해야 하므로, 선택지가 아니라 전제로 둔다.

## 결정

A. 다섯 계층을 유지하면서 다음 네 가지를 한다. 1~3은 2026-11-05에 마쳤다.

1. **판정 결과를 구조화된 데이터로 돌려준다.** `domain/checking/system.py`의 `System`이 바꿀 수 있는 수치(`Parameter`)와 조건(`Condition`)을 선언하고, `evaluate(symbol, candles, overrides)`가 `Evaluation`(조건별 `ConditionResult`: 키, 매수·매도, 켜짐, 값, 계산 불가 이유)을 돌려준다. 문장은 `domain/checking/report.py`가 만든다. 사용자가 바꾼 수치는 `overrides`로 받아 기본값을 덮어쓴다.
2. **외부 연동 인터페이스는** `repositories/base.py` **한 곳에 둔다.** (2026-11-10 위치 변경: `services/ports.py`, 구현체는 `adapters/` — [ADR-0020](0020-adapters-and-ports.md)) `SymbolRepository`, `AccountRepository`(commit·rollback 포함), `IdentitySource`, `MarketDataSource`, `Notifier`. 예외도 `RepositoryConflict`, `MarketDataError`, `NotifyError` 셋으로 감싸서 올린다. services는 이 인터페이스만 import하고, 어느 구현체를 쓸지는 조립 지점인 `create_app`과 `cli`에서 한 번 정해 주입한다. services의 import 줄은 테스트로 검사한다.
3. **외부 HTTP 호출은 httpx 비동기로 통일한다.** 토스·슬랙을 바꿨고, 스레드로 감싸던 코드가 사라지면서 `run_once`도 async가 됐다. 구현체는 `http: httpx.AsyncClient | None`을 받으므로 테스트에서 `MockTransport`를 넣을 수 있다.
4. **candles 테이블을 만들기 전에 Alembic을 넣는다.** plan.md 12번 1단계의 첫 작업으로 한다. 그때 `create_all`을 걷어내고, 기존 `signal.db`는 `stamp head`로 맞춘다. → 2026-11-18 넣음 (2-1단계 첫 작업). 개발 DB가 MySQL로 바뀌어 `stamp head` 대신 개발 DB를 새로 만들고 `upgrade head`로 맞춘다. `create_all`로 만든 옛 테이블은 `alert_requests`가 없어 `stamp`하면 실제와 기록이 어긋난다.

## 이유

2026-11-05에 A를 고른 이유는 다섯 가지다. 그림과 자세한 설명은 [server/docs/architecture.md](../../server/docs/architecture.md) 4절에 있다.

1. **B로 바꿔도 이름만 바뀐다.** services는 이미 Protocol(인터페이스)만 알고, 토스·슬랙 같은 구현체는 `create_app`·`cli`가 골라 주입하고 있었다. Hexagonal의 핵심은 이미 되어 있어서, B로 가면 폴더 이름과 import 줄만 바뀐다.
2. **앞으로 만들 기능이 구조를 흔들지 않는다.** plan 12번의 여섯 단계(일봉 저장, 수치, 즐겨찾기, 회원별 검사, 차트, 푸시)는 모두 구현체 파일과 API 경로를 더하는 일이고, domain과 services의 인터페이스는 바뀌지 않는다. C(기능별 모듈)는 회원별 검사 하나가 모듈 다섯 개를 모두 읽어야 해서 나눈 의미가 없다.
3. **테스트에서 외부 연동을 쉽게 가짜로 바꾼다.** `create_app`에 인자 세 개(구글 로그인, 시세, 알림)만 넘기면 외부 연동이 모두 가짜로 바뀐다. 그래서 테스트는 네트워크 없이 돈다.
4. **이력서에 남는 숫자는 기능에서 나온다.** 폴더 이름을 바꾸는 일은 숫자로 남지 않는다. 구조는 기능 개발을 막지 않을 만큼만 정하고, 시간은 기능에 쓴다. (2026-11-20 고침: 처음엔 "첫 버전은 혼자 쓴다"를 같이 근거로 적었다. 설계는 여러 사용자를 전제로 하므로(plan.md 6번) 그 말은 지웠다. 이 이유는 사용자 수와 상관없이 성립한다.)
5. **나중에 B나 C로 가는 길이 막히지 않는다.** 파일이 이미 역할별로 나뉘어 있어서, 바꿀 때는 옮기기만 하면 되고 다시 짤 필요는 없다. 실제로 2026-11-10에 B로 옮길 때 파일 이름과 import 줄만 고쳤다 ([ADR-0020](0020-adapters-and-ports.md)).

> 레이어드에 헥사고날 아키텍처를 반영하기 편하고, 앞으로의 기능을 추가해도 구조가 변하지 않는다. 테스트를 쉽게 작성할 수 있다.

## 트레이드오프

### 얻는 것

> 쉬운 확장과 테스트가 가능하다.

### 잃는 것

> 계층별로 나누면 폴더 이름이 모든 외부 연동을 설명하지 못함. repository에 모든기능이 들어감.

## 다시 볼 때

- **작업 실행(Taskiq).** 지금은 함수 호출과 다를 바 없다. 상황형 질문: 07:10 검사가 KIS 타임아웃으로 종목마다 30초씩 걸릴 때 `GET /v1/accounts/me`가 같이 늦어지는가? 그 답에 따라 "실제 브로커 + 워커 분리", "Taskiq 제거", "OS 스케줄러가 `--once` 호출" 중 하나를 고른다. plan.md 12번 4단계(사람별 검사) 전에 정한다. → 2026-11-10 정함: 배치 분리 + `check_runs` + Outbox + Kafka ([ADR-0019](0019-batch-outbox-kafka.md)).
- **저장.** SQLite 유지 + compose의 MySQL 제거, 또는 MySQL로 맞춤. Alembic을 넣을 때(12번 1단계) 같이 정한다. → 2026-11-10 개발 DB는 MySQL로 정함 ([ADR-0017](0017-mysql-for-development.md)).
- **C로 갈 때.** 기능이 쌓여 "이 폴더만 보면 이 기능이 다 보인다"가 필요해질 때. 그때 이 ADR을 대체하는 새 ADR을 쓴다.
- `check_service.execute_check`는 아직 `SqlAlchemySymbolRepository`를 직접 만든다. 요청마다 세션을 열어야 하기 때문이다. 사람별 검사로 바꿀 때 같이 본다.
