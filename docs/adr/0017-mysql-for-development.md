# ADR-0017: 개발 DB는 Docker MySQL 8.4 — 테스트는 SQLite 메모리 DB 그대로

> (선택) English one-liner:

- 상태: 결정됨
- 날짜: 2026-11-10
- 관련: [ADR-0002](0002-server-architecture.md) "다시 볼 때"의 저장, [ADR-0011](0011-db-conventions.md) DB 컨벤션, [ADR-0012](0012-utc-everywhere.md) 시각은 UTC, `server/compose.yaml`, `server/src/signals/core/database.py`

## 맥락

사용자가 "도커에 MySQL을 쓰고 있으니 코드도 MySQL로 맞아야 하지 않나"라고 물었다 (2026-11-10). 확인해 보니:

- `compose.yaml`(MySQL 8.4, 호스트 3307)과 `.env.example`의 `MYSQL_*`는 있었지만, 서버는 `SIGNAL_DATABASE_URL=sqlite+aiosqlite`로 `signal.db` 파일을 쓰고 있었다. MySQL 드라이버도 없었다. ADR-0002에 이미 적어 둔 "문서와 코드가 다르다"는 문제가 그대로 남아 있었다.
- `signal-mysql` 컨테이너는 만들어진 적이 없었다. 옛 이름 `hujimoto-mysql`(같은 3307)이 멈춘 채 남아 있었다.
- compose의 `TZ: Asia/Seoul`이 ADR-0012(모든 시각은 UTC)와 맞지 않았다.
- `signal.db`에는 회원·세션·접속기록 행이 없어서 옮길 데이터도 없었다.

ADR-0002·0011은 SQLite냐 MySQL이냐를 3단계(Alembic을 넣을 때)로 미뤘다. 3단계 `daily_candles`부터 데이터가 크게 쌓이고, 공개할 때는 AWS의 관리형 DB(RDS)를 쓸 가능성이 높다.

## 선택지

| | 방법 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| A | SQLite 유지, compose의 MySQL 제거 | 설치할 것이 없다. 파일 하나 | 운영 DB와 다르다. SQLite는 `String(n)` 길이를 검사하지 않고 비교 규칙도 달라, "개발에선 됐는데 운영에서 깨지는" 일이 생긴다 |
| B | **개발 DB는 MySQL, 테스트는 SQLite 메모리 DB** | 손으로 돌릴 때는 운영과 같은 DB. 테스트는 지금처럼 빠르고 Docker 없이 돈다 | MySQL에서만 생기는 차이는 테스트가 못 잡는다. 따로 통합 테스트가 필요하다 |
| C | 개발·테스트 모두 MySQL | 차이가 없다 | 테스트할 때마다 Docker가 떠 있어야 하고 느리다. Windows·Mac 모두에서 준비가 더 든다 |
| D | 3단계까지 미룸 | 지금 할 일 없음 | `daily_candles`가 쌓인 뒤 옮기면 비싸다 |

## 결정

B.

- 개발 DB: Docker `mysql:8.4`, 컨테이너 `signal-mysql`, 호스트 포트 3307, `utf8mb4` / `utf8mb4_unicode_ci`.
- **MySQL 서버 시각도 UTC**: compose `TZ: UTC`, `--default-time-zone=+00:00`. `NOW()`, `CURRENT_TIMESTAMP`, 로그가 한국 시간으로 찍히지 않는다.
- 주소는 `SIGNAL_DATABASE_URL=mysql+aiomysql://<사용자>:<비밀번호>@127.0.0.1:3307/signal?charset=utf8mb4` 한 줄. 코드는 DB 종류를 모른다. 드라이버는 `aiomysql`이고, MySQL 8의 기본 인증(`caching_sha2_password`)에 필요해서 `cryptography`도 같이 넣는다.
- MySQL에서만 필요한 엔진 설정은 `make_engine` 한 곳에 둔다: `pool_pre_ping`(꺼낸 연결이 살아 있나 먼저 본다), `pool_recycle=3600`(MySQL `wait_timeout`에 끊기기 전에 새로 연다).
- MySQL `DATETIME`은 기본이 초 단위라 마이크로초를 버리므로, `UtcDateTime`은 MySQL에서 `DATETIME(6)`(마이크로초까지)으로 만든다.
- 테스트는 지금처럼 SQLite 메모리 DB. MySQL 통합 테스트는 Alembic을 넣을 때(3단계) 같이 정한다.
- SQLite는 지우지 않는다. `.env` 주소만 바꾸면 Docker 없이도 돈다.
- MySQL `.env`의 `MYSQL_HOST`는 아무도 읽지 않아 `.env.example`에서 뺐다. 서버는 `SIGNAL_DATABASE_URL`만 본다.

2026-11-10 실제로 확인한 것: 테이블 4개가 만들어짐, 유일 제약 이름이 `uq_members_provider_subject`(NAMING_CONVENTION), `+09:00` 시각을 넣으면 `00:30:15.123456`(UTC, 마이크로초 유지)으로 저장되고 같은 순간으로 읽힘, `String(32)`에 40자를 넣으면 MySQL이 거부(1406), `uv run signal`로 서버가 MySQL에서 뜨고 `GET /` 응답.

## 이유

> 내 말로 다시 쓰기. "개발 DB는 MySQL로 바꾸면서 테스트는 SQLite로 남긴 이유"를 두 문장으로 여기 적는다.
>

## 트레이드오프

### 얻는 것

>

### 잃는 것

>

## 다시 볼 때

- **Alembic을 넣을 때 (3단계).** `create_all`을 걷어낸다. MySQL에서 마이그레이션을 돌리는 통합 테스트를 몇 개 둘지 정한다.
- **운영 DB를 고를 때 (공개 전).** AWS RDS MySQL 8.4 그대로인지, PostgreSQL로 갈지. 실시간 대비 시계열 저장소(ADR-0015)와 같이 본다.
- **옛 컨테이너 `hujimoto-mysql`.** 같은 3307을 써서 둘을 동시에 켜면 포트가 충돌한다. 볼륨 `hujimoto_mysql-data`에 남길 데이터가 없으면 지운다 (사용자가 정한다).
