# ADR-0011: DB 컨벤션 — SQL 관례를 따로 두고, SQLAlchemy 이름 규칙으로 적용한다

> (선택) English one-liner:

- 상태: 결정됨
- 날짜: 2026-11-10
- 관련: [docs/conventions.md](../conventions.md) 12번 (원본), [ADR-0002](0002-server-architecture.md) 4번 Alembic, [ADR-0009](0009-api-contract.md) API 계약, [plan.md](../../plan.md) 9번 데이터

## 맥락

앞으로 테이블이 다섯 개 늘어난다 (`candles`, 매매법 수치, 즐겨찾기, 기기, 알림 기록 — plan.md 9번). 사용자가 물었다: DB 컨벤션이 따로 있는가, 아니면 파이썬 컨벤션에 SQLAlchemy를 적용하면 맞춰지는가.

테이블·컬럼 이름, 키, 제약 이름, 저장 타입, 마이그레이션처럼 DB에 남는 것은 파이썬 코드 구조와 따로 정해야 한다. 나중에 다른 언어나 도구가 같은 DB를 읽어도 그대로 남는 규칙이기 때문이다. SQLAlchemy는 매핑 도구일 뿐이라 이런 규칙을 강제하지 않는다.

지금 테이블(2026-11-10, `signal.db`)을 보니 이랬다.

- 이름은 이미 `snake_case` 복수형이다 (`members`, `sessions`, `access_logs`, `symbols`).
- 순간을 담는 컬럼을 `VARCHAR(40)` 문자열로 저장한다 (`created_at`, `age_affirmed_at`, `access_logs.at`).
- 외래키를 선언하지 않았다 (`sessions.member_id`, `access_logs.member_id`).
- 제약에 이름을 붙이지 않았다 (`UNIQUE (provider, subject)`). 이름 없는 제약은 Alembic 마이그레이션에서 지우거나 바꿀 수 없고, SQLite는 테이블을 다시 만드는 방식(batch)으로 바꾸기 때문에 이름이 더 중요하다.
- 컬럼이 `NOT NULL`이라서 탈퇴하면 `access_logs.member_id`를 빈 문자열로 덮어쓴다.

## 선택지

| | 방법 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| A | 파이썬 컨벤션만 (클래스 이름에서 테이블 이름을 그때그때) | 문서가 하나 줄어듦 | 키·타입·제약 이름·마이그레이션 규칙이 비어 테이블마다 달라짐 |
| B | **DB 컨벤션을 따로 두고, 반복되는 것(제약 이름)은 SQLAlchemy `naming_convention`으로 자동 적용** | 테이블마다 DB 구조가 같음. 마이그레이션이 안전함 | 지금 테이블 세 군데를 마이그레이션으로 맞춰야 함 |

키를 고르는 방법:

| | 방법 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| C | 모든 테이블에 대리키 `id` | 규칙 하나 | `candles`는 `(symbol, session_date)`로만 찾고 덮어쓰는데 쓸모없는 컬럼과 인덱스가 하나 더 생김 |
| D | **회원 데이터는 UUID `id` + 유일 제약, 시세는 자연키, 쌓이기만 하는 기록은 정수 `id`** | 데이터 성격에 맞음. `candles` upsert가 기본키로 바로 됨 | 규칙이 셋 |

## 결정

B와 D. 규칙 전체는 [conventions.md 12번](../conventions.md#12-db)이 원본이다. 요점:

- 테이블은 `snake_case` 복수형으로 쓰고, 컬럼 이름은 용어집·API 필드에 맞춘다. 순간은 `_at`, 날짜는 `_date`, 외래키는 `member_id`처럼 쓴다. 컬럼에 테이블 이름을 반복하지 않고, 개수는 `_count`로 쓰며 단위는 이름에 넣는다 (`horizon_days`).
- 인덱스는 외래키와 자주 찾는 컬럼에만 만든다. 복합 인덱스는 등호로 찾는 컬럼을 앞에, 범위·정렬 컬럼을 뒤에 둔다. CHECK 제약은 이름을 직접 붙인다. 이름은 63자를 넘기지 않는다.
- 문자열 길이는 종류별로 같게 둔다 (UUID 36, 해시 64, 이메일 320, 통화 3, 시장 2, 짧은 키 32, 외부 식별자 255). 시각·UUID 기본값은 DB가 아니라 파이썬 코드가 넣는다.
- 제약·인덱스 이름은 `core/database.py`의 `NAMING_CONVENTION`이 만든다 (`pk_`, `fk_`, `uq_`, `ix_`, `ck_`). **2026-11-10에 코드에 넣었다.** 새 테이블부터 이름이 붙고, 기존 인덱스 이름(`ix_sessions_member_id`)은 그대로다.
- 순간은 `UtcDateTime`(TypeDecorator: 시간대 없는 값은 거부, UTC로 저장, 읽을 때 UTC를 붙임, [ADR-0012](0012-utc-everywhere.md)). 2026-11-10에 처음엔 `DateTime(timezone=True)`로 적었다가, SQLite·MySQL은 이 설정으로도 시간대를 저장하지 않아 고쳤다. 가격은 `Numeric(20, 6)`, 정해진 값 몇 개는 `String` + `CHECK`(DB 전용 ENUM은 쓰지 않음), 매매법마다 형식이 다른 수치는 `JSON`.
- 외래키는 선언하고, 회원 삭제는 `erase()` 한 곳에서 명시적으로 한다.
- 테이블 변경은 Alembic 마이그레이션으로만. 적용한 파일은 고치지 않는다.
- 지금 테이블과 다른 세 군데(문자열 시각, 외래키, 제약 이름)는 Alembic을 넣을 때 첫 마이그레이션들로 맞춘다. `access_logs.member_id`는 `nullable`로 바꾸고 빈 문자열 대신 `NULL`을 쓴다.
- plan.md 9번 초안 이름 `settings`·`watchlist`는 복수형 규칙에 맞춰 `method_settings`·`watchlist_items`로 쓴다.
- (2026-11-10 덧붙임) 이 ADR의 `candles`는 [ADR-0015](0015-realtime-readiness.md)에서 `daily_candles`로 이름을 정했다.

## 이유

> 내 말로 다시 쓰기. "`candles`만 자연키를 기본키로 쓰는 이유"를 두 문장으로 여기 적는다.
>

## 트레이드오프

### 얻는 것

>

### 잃는 것

>

## 다시 볼 때

- **SQLite냐 MySQL이냐.** ~~ADR-0002 "다시 볼 때"대로 Alembic을 넣을 때(3단계) 정한다.~~ 2026-11-10 개발 DB는 MySQL, 테스트는 SQLite 메모리 DB로 정함 ([ADR-0017](0017-mysql-for-development.md)). 이 컨벤션은 둘 다에서 동작하는 것만 골랐다 (ENUM 대신 CHECK, JSON).
- **SQLite 외래키.** SQLite는 연결마다 `PRAGMA foreign_keys=ON`을 켜야 외래키를 지킨다. 외래키를 선언하는 첫 마이그레이션 때 엔진 설정에 같이 넣는다.
- **`candles`가 커질 때.** 행 수는 회원 수가 아니라 **저장한 종목 수** × 5년(약 1,250거래일)이다. 회원이 늘면 담고 여는 종목이 다양해져 상장 종목 전체에 가까워진다. 한국만 약 2,600종목이면 약 330만 행, 미국까지 1만 종목이면 약 1,250만 행이다. 이 규모를 전제로 기본키 `(stock_id, session_date)`가 "이 종목의 이 기간" 조회를 받게 했다(ADR-0023). 천만 행대에서 느려지면 파티셔닝과 보관 기간을 다시 본다. (2026-11-20 고침: 처음엔 "혼자 쓰는 동안은 크지 않다"였다.)
