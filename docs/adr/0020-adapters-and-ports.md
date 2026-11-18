# ADR-0020: `repositories/`를 `adapters/`로, 포트(Protocol)는 `services/ports.py`로 — services의 import는 허용 목록으로 검사한다

> (선택) English one-liner:

- 상태: 결정됨. [ADR-0002](0002-server-architecture.md) 결정 2번("외부 연동 인터페이스는 `repositories/base.py` 한 곳에")에서 정한 위치를 바꾼다. 규칙(services는 포트만 안다)은 그대로다
- 날짜: 2026-11-10
- 관련: [ADR-0002](0002-server-architecture.md) 서버 구조, [ADR-0016](0016-market-data-adapters.md) 시세 어댑터, [ADR-0019](0019-batch-outbox-kafka.md) 배치·Outbox·Kafka, [ADR-0010](0010-glossary.md) 이름 바꾸기는 이름만 담는 커밋으로, 면접 노트 `notes/interview/signal-market-data-adapter.md` Q2

## 맥락

사용자가 "repositories 폴더의 개념이 헷갈린다"고 물었다 (2026-11-10). 들여다보니:

1. **이름이 실제 역할보다 좁다.** `repositories/`에는 DB 저장소(`symbol_repo.py`, `account_repo.py`)뿐 아니라 토스(`toss.py`), 구글 로그인(`google_identity.py`), 슬랙(`slack.py`), 터미널(`console.py`), 시세 출처 조립(`market_data.py`), 포트(`base.py`)가 같이 있었다. Repository 패턴(저장된 데이터를 메모리 컬렉션처럼 다루게 해 주는 패턴)에 들어맞는 건 DB 저장소 둘뿐이다. ADR-0002도 이 점을 단점으로 적었다("`repositories`에 KIS·FCM도 들어감").
2. **포트가 어댑터 폴더에 있다.** 포트는 안쪽(services)이 외부 시스템에 바라는 기능을 적은 인터페이스인데, 구현체와 같은 폴더인 `repositories/base.py`에 있었다. 그래서 폴더만 보고는 의존 방향(화살표)을 알 수 없다.
3. **규칙에 구멍이 있다.** `services/check_service.py`와 `services/measure_service.py`가 `SqlAlchemySymbolRepository`를 직접 import하고, 그 안에서 세션을 열어 구현체를 만들었다. 규칙을 검사하는 테스트(`test_services_import_shapes_not_implementations`)는 **금지 목록**(`toss`, `slack`, `kis`, `google_identity`, `account_repo`, `sqlalchemy.exc`) 방식이라 목록에 없는 `symbol_repo`를 잡지 못했다.

2단계(검색)에서 종목 저장소가 커지고, 2-1단계(ADR-0019)에서 `alerts`, `check_runs`, 릴레이, Kafka 소비자가 생긴다. 그 전에 옮기는 편이 비용이 가장 적다.

## 선택지

### 폴더

| | 구조 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| A | 그대로 (`repositories/`) | 바꿀 것 없음 | 위 1·2번 |
| B | `repositories/`는 DB만, 외부 API는 `clients/` | Repository라는 이름이 역할과 맞는다 | 포트를 어디에 둘지 여전히 애매. 폴더가 둘로 갈라진다 |
| C | **`adapters/`(외부 시스템에 닿는 구현체 전부, 종류별 하위 폴더) + `services/ports.py`(포트)** | 이름과 역할이 맞는다. 화살표 `services → ports ← adapters`가 폴더로 보인다. KIS·FCM·코스콤·Kafka가 들어갈 자리가 미리 보인다 | import 경로가 모두 바뀐다(코드 19개 파일). 포트·어댑터라는 말을 알아야 한다 |

### 규칙 검사

| | 방법 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| D | 금지 목록에 `symbol_repo` 더하기 | 한 줄 | 새 구현체가 생길 때마다 더해야 하고, 잊으면 다시 구멍이 생긴다 |
| E | **허용 목록: services는 표준 라이브러리와 `signals.core`·`signals.domain`·`signals.services`만 import한다** | 어댑터가 몇 개 늘어도 테스트를 고치지 않는다. SQLAlchemy·httpx·FastAPI 같은 외부 라이브러리도 막힌다 | services에서 외부 라이브러리가 정말 필요하면 이 ADR을 고쳐야 한다 |

## 결정

C와 E.

| 전 | 후 |
| --- | --- |
| `repositories/base.py` | `services/ports.py` |
| `repositories/tables.py`, `symbol_repo.py`, `account_repo.py` | `adapters/db/` 같은 이름 |
| `repositories/toss.py` | `adapters/market_data/toss.py` |
| `repositories/market_data.py` (`build_market_data`) | `adapters/market_data/__init__.py` |
| `repositories/google_identity.py` | `adapters/identity/google.py` |
| `repositories/slack.py`, `console.py` | `adapters/notify/` 같은 이름 |

- Repository라는 말은 `adapters/db/`의 클래스 이름(`SqlAlchemySymbolRepository` 등)과 포트 이름(`SymbolRepository`, `AccountRepository`)에 남는다.
- 구현체는 조립 지점(`create_app`, `cli`. `tasks.py`는 2026-11-18에 없앴다)에서 만들어 services에 주입한다(의존성 주입). services 안에서는 구현체를 만들지 않는다. 세션이 필요한 저장소는 "열 때마다 새 세션으로 저장소를 주는 함수"(`SymbolRepositoryFactory`)를 넘긴다. 시세를 받는 동안 DB 연결을 붙잡지 않으려고, 종목을 읽는 짧은 동안만 연다.
- 커밋은 셋으로 나눈다. 이 ADR → 이름 바꾸기만(동작·테스트 수 그대로) → 위반 고치기 + 허용 목록 테스트.
- 이 ADR 전에 쓴 ADR·노트의 `repositories/…` 경로는 위 표로 읽는다. 지금 쓰는 문서(README, architecture, conventions, CLAUDE.md, 패키지 docstring)는 새 경로로 고친다.

## 이유

> 내 말로 다시 쓰기. "금지 목록이 아니라 허용 목록으로 검사하는 이유"를 두 문장으로 여기 적는다.
>

## 트레이드오프

### 얻는 것

>

### 잃는 것

>

## 다시 볼 때

- **2-1단계(ADR-0019).** `alerts`·`check_runs` 저장소는 `adapters/db/`, 릴레이의 Kafka 발행과 소비자는 `adapters/queue/`(가칭)에 둔다. 릴레이·소비자의 흐름 자체는 services에, 포트는 `ports.py`에 둔다.
- **api가 구현체를 직접 만드는 곳.** `api/v1/accounts.py`가 요청마다 `SqlAlchemyAccountRepository(session)`을 만든다. api는 입구라 지금은 허용하지만, 테스트에서 가짜를 넣기 어려워지면 `create_app`이 넘기는 방식으로 바꾼다.
- **services가 외부 라이브러리를 꼭 써야 할 때.** 허용 목록을 넓히지 말고 먼저 포트로 감쌀 수 있는지 본다.
