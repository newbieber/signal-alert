# signal

정해 둔 종목이 매매법 조건에 맞을 때 알림을 보내는 서버다. 회원이 앱에서 직접 종목을 담고 매매법을 적용하는 기능은 아직 없다. 주문은 내지 않는다.

웹은 [`../web`](../web), 앱은 [`../app`](../app)에 있고, 둘 다 이 서버의 `GET /`를 호출한다. 검사와 슬랙 알림도 이 서버가 맡는다.

## 지금 되는 것

**알림 요청**이 있는 한국·미국 종목의 **끝난 일봉**을 하루 한 번 검사하고, 요청한 조건만 알린다. 알림 요청은 `alert_requests` 테이블에 종목과 매매법만 담고, 조건은 그 매매법의 모든 조건으로 본다 ([ADR-0022](../docs/adr/0022-stock-list-and-alert-requests.md)). 조건마다 어제 봉까지로 한 번 더 판정해서 **어제는 꺼져 있다가 오늘 켜진** 조건만 `#signal`에 따로 글을 보내고, 어제도 켜져 있던 조건은 터미널에 "계속 켜짐"으로만 남긴다. 그래서 지난 알림을 DB에 저장해 두지 않아도 같은 알림이 매일 반복되지 않는다.

시세는 토스증권 Open API에서 수정주가 기준 일봉으로 받는다. 한 번에 200개를 받으므로 RSI, MACD, 일목 계산에 필요한 기간이 다 들어온다. 주문 API는 호출하지 않는다.

판정은 끝난 거래일로만 한다. 한국은 15:30, 미국은 뉴욕 시각 16:00가 지난 평일을 끝난 거래일로 본다. 그 시각 전의 봉은 판정에서 빼고, 가격만 메시지에 `오늘 봉 … (마감 전)`으로 적는다. 휴장일 달력이 없어서 휴장일에는 마지막으로 끝난 거래일을 다시 본다.

종목 선정(매출·이익·배당)은 하지 않는다. 알림도 단계를 나누지 않고 조건이 켜졌다는 사실만 보낸다. 1:2:6 분할 매수는 나중에 만들 채점 기능의 규칙 초안에 적어 두었다 ([plan.md 부록 A](../plan.md#부록-a-채점-규칙-초안-추후-개발)).

## 정해 두었고, 아직 없는 것

가입은 실제로는 구글 계정만 받고, 비밀번호 칸은 만들지 않는다. 회원은 공급자 이름과 그 공급자가 준 사용자 ID로 구분한다. 예를 들면 `google`과 구글이 준 사용자 ID다. 나머지 공급자 버튼은 화면에 보이기만 하고 정보는 받지 않는다.

버튼 순서는 기기 설정의 **지역**을 따른다. 언어가 영어여도 지역이 한국이면 한국 순서를 쓰고, 구글을 맨 앞에 둔다.

| 지역 | 버튼 순서 |
| --- | --- |
| 한국 | 구글, 애플, 카카오, 네이버 |
| 일본 | 구글, 애플, 라인, 야후재팬 |
| 대만·태국 | 구글, 애플, 라인 |
| 중국 | 위챗, 애플 |
| 그 밖 | 구글, 애플 |

실제로 처음 연결하는 공급자는 구글이다. 아이폰에서 다른 소셜 로그인을 넣으면 애플 로그인도 함께 보여 준다. 순서는 `accounts/login_providers.py`에서 정한다.

즐겨찾기와 매매법은 회원마다 따로 저장한다. 알람 채널도 회원마다 고를 수 있게 넓힐 예정이다. 그전까지는 슬랙 한 곳으로 보내고, 회원이 여럿이 되면 글에 누구의 종목인지 적는다.

매매법은 당분간 아래 후지모토 방식 하나만 둔다.

## 조건

기간은 RSI 14, MACD 12·26·9, 일목 9·26·52를 쓴다.

| 순서 | 매수 | 매도 |
| --- | --- | --- |
| RSI | 30 이하 | 70 이상 |
| MACD | 선이 시그널 위이고, 어제 선보다 높음 | 선이 어제보다 낮고, 시그널이 선 위 |
| 일목 | 삼역호전 | 없음 |

삼역호전은 같은 봉에서 다음 세 가지가 함께 성립하는 경우다. 전환선이 기준선보다 위에 있고, 종가가 구름 상단보다 위에 있고, 오늘 종가가 26일 전 고가보다 높다. 오늘 자리에 그려지는 구름은 26일 전에 계산한 선행스팬이다.

## 스택

칸마다 하나씩 골랐다.

| 칸 | 쓰는 것 |
| --- | --- |
| 프레임워크 | FastAPI. 비동기로 포트를 열고, `/docs`에 API 문서를 만들어 준다. |
| 검증 | Pydantic v2. 환경 변수와 HTTP 응답을 검증한다. |
| 저장 | SQLAlchemy 2.0 비동기. 개발 DB는 Docker MySQL 8.4(`aiomysql`), 테스트는 SQLite 메모리 DB ([ADR-0017](../docs/adr/0017-mysql-for-development.md)). |
| 작업 | 매일 검사는 API 서버 밖의 배치 입구 `--once` 하나다. 로컬은 `--schedule` 프로세스가 07:10에 부르고, 같은 시장·거래일은 `check_runs`가 한 번만 진행시킨다. 검사는 알림을 보내지 않고 `alerts`(outbox)에 넣고, 릴레이가 Kafka에 넣고, 소비자(`--consume`)가 슬랙에 보낸다 ([ADR-0019](../docs/adr/0019-batch-outbox-kafka.md)). Taskiq는 2026-11-18에 걷어 냈다. |
| 외부 HTTP | httpx 비동기. 토스, 슬랙, 구글 모두 같다. 어댑터가 `http` 인자로 클라이언트를 주입받으므로 테스트에서는 가짜 클라이언트를 넣는다. |
| 의존성 | FastAPI `Depends`. 세션은 요청마다 열고 닫는다. |
| 포맷·린트 | ruff. 설정은 `pyproject.toml`의 `[tool.ruff]`, 규칙은 [컨벤션](../docs/conventions.md) ([ADR-0008](../docs/adr/0008-conventions.md)). |

## 폴더

패키지별 역할은 [`docs/project.md`](docs/project.md)에 모아 두었고, 원본은 각 `__init__.py`다. 구조 그림과 흐름은 [`docs/architecture.md`](docs/architecture.md), 결정 기록은 [ADR-0002](../docs/adr/0002-server-architecture.md)에 있다.

코드는 `src/signals/`, 테스트는 `tests/`에 있다. 테스트는 `uv sync`로 설치한 패키지를 import한다. 폴더 하나는 한 가지 일만 맡는다.

| 계층 | 폴더 | 하는 일 |
| --- | --- | --- |
| 설정 | `core` | 환경 변수, DB 엔진. |
| 도메인 | `domain` | 봉, 지표, 매매법, 로그인 버튼 순서. FastAPI와 SQLAlchemy에 의존하지 않는다. 매매법은 바꿀 수 있는 수치와 조건을 선언하고, 판정 결과를 구조화된 데이터(`Evaluation`)로 돌려준다. 문장 템플릿(지표 읽기 `Indicator.reading`, 조건 설명 `Condition.detail`)도 매매법이 선언하고, `checking/report.py`는 거기에 숫자를 채운 뒤 종목·날짜·종가만 붙인다. 그래서 매매법이 늘어도 report.py는 고치지 않는다. |
| 포트 | `services/ports.py` | 포트(Protocol). 목록과 구현체 짝은 [아키텍처 2절](docs/architecture.md#2-포트와-구현체의-짝). |
| 어댑터 | `adapters` | 포트의 구현체. `db/`(SQLAlchemy 저장소·테이블, 알림 요청 포함), `market_data/`(토스), `identity/`(구글), `notify/`(슬랙·터미널), `queue/`(Kafka) ([ADR-0020](../docs/adr/0020-adapters-and-ports.md)). |
| 서비스 | `services` | 종목을 읽어 검사하고 알림을 보내며, 매일 정해진 시각에 작업을 넣는다. 저장소와 외부 시스템은 `ports.py`의 포트로만 다룬다. 어떤 구현체를 쓸지는 `create_app`·`cli`가 정해서 주입한다. services의 import는 테스트가 허용 목록(표준 라이브러리 + `signals.core`·`domain`·`services`)으로 검사한다. |
| API | `api/v1` | HTTP 응답 형식과 경로. |

`domain/checking`의 그룹 순서는 `breakout`, `chart`, `structure`, `scale`, `quant`, `wave`, `macro`이고, 트레이더 한 명당 파일이 하나다. 실제 계산이 들어 있는 파일은 `chart/fujimoto.py`뿐이며, 이 파일이 수치 기본값(RSI 14·30·70, MACD 12·26·9, 일목 9·26·52)과 조건 다섯 개를 선언한다. 지금은 모든 검사가 기본값으로 돈다. 실적·자산으로 종목을 고르는 가치 공식은 여기에 없다. 서버와 배치는 `cli.py`가 띄운다.

로그인·회원가입 화면은 웹과 앱에 있다. 서버는 구글 인증 코드를 검증하고, 세션 토큰은 해시만 저장한다. 열람·정정·처리정지·탈퇴는 로그인한 뒤 `/v1/accounts/me`에서 하고(열람에는 저장한 내 수치 `settings`도 들어 있다, ADR-0028), 처리방침은 `GET /v1/privacy`로 내려 준다. 지켜야 할 조건은 [`../accounts-privacy.md`](../accounts-privacy.md)에 정리했다. 즐겨찾기 화면은 아직 없다. 회원별 알림이 생기면 `alerts_allowed`가 처리정지 여부를 따른다. 그 화면이 생겨도 시세와 판정은 지금 폴더의 코드를 그대로 호출한다.

## 실행

명령은 Windows PowerShell과 Mac이 같고, `server` 폴더에서 실행한다.

먼저 개발 DB(MySQL)를 띄운다. Docker Desktop이 켜져 있어야 한다.

```
docker compose up -d     # MySQL 8.4(3307) + Kafka 4.1(9094) + Redis 8(6380). 처음 한 번은 준비에 30초쯤 걸린다
docker compose ps        # mysql STATUS가 healthy면 준비됨
docker compose down      # 끌 때. 데이터는 볼륨 mysql-data·kafka-data·redis-data에 남는다
```

Kafka는 알림 큐다. 릴레이가 알림 번호를 토픽 `signal.alerts`에 넣고 소비자가 읽어 슬랙에 보낸다. 토픽은 릴레이·소비자가 시작할 때 없으면 만든다. 다른 Kafka의 기본 포트 9092와 겹치지 않게 9094를 쓴다(`.env`의 `KAFKA_PORT`, `SIGNAL_KAFKA_BOOTSTRAP`). 확인 명령(공통):

```
docker exec signal-kafka /opt/kafka/bin/kafka-get-offsets.sh --bootstrap-server 127.0.0.1:9094 --topic signal.alerts
docker exec signal-kafka /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server 127.0.0.1:9094 --describe --group signal-alert-sender
```

첫 줄은 토픽에 쌓인 메시지 수, 둘째 줄은 소비자가 어디까지 읽었는지(`CURRENT-OFFSET`)와 남은 수(`LAG`)다.

그다음 테이블을 만든다. 서버는 테이블을 만들지 않는다. 테이블을 만들고 바꾸는 일은 Alembic 마이그레이션(`migrations/versions/`)만 한다 (conventions 12-4).

```
uv run alembic upgrade head      # 아직 적용하지 않은 마이그레이션을 차례대로 적용
uv run alembic current           # 이 DB가 어디까지 적용됐는지
uv run alembic history           # 마이그레이션 목록
```

서버와 CLI는 켜질 때 DB가 최신 마이그레이션(head)까지 적용됐는지 **확인만** 하고, 다르면 "먼저 uv run alembic upgrade head 를 실행하세요" 한 줄을 남기고 시작하지 않는다 (`adapters/db/schema.py`). 마이그레이션을 직접 돌리지는 않는다. 여러 대가 동시에 돌리면 겹치기 때문에, 배포의 한 단계가 한 번만 돌린다. DB에 연결하지 못할 때도 CLI는 한 줄만 남긴다.

DB 주소는 서버와 같은 `.env`의 `SIGNAL_DATABASE_URL`을 읽는다. `alembic.ini`에는 적지 않는다. Docker 없이 돌리려면 이 값을 `sqlite+aiosqlite:///signal.db`로 바꾼다.

테이블을 바꿀 때는 `tables.py`를 고친 뒤 `uv run alembic revision --autogenerate -m "add nickname to members"`로 초안을 만들고, 파일을 읽고 고친 다음 커밋한다. autogenerate는 초안이다. 이름 바꾸기를 지우고 새로 만들기로 읽거나, 이미 있는 행에 넣을 값을 모른다.

```
uv sync
uv run signal                      # API 서버 (검사는 돌리지 않음)
uv run signal --schedule           # 로컬 스케줄러: 매일 07:10에 --once와 같은 검사
uv run signal --consume            # 소비자: Kafka에서 알림을 읽어 슬랙에 보냄 (따로 띄워 둠, Ctrl+C로 끔)
uv run signal --once               # 매일 검사 지금 한 번 (이미 돌았으면 건너뜀) + 릴레이
uv run signal --relay              # alerts에 남은, 큐에 안 넣은 알림만 Kafka에 넣음
uv run signal --once --no-notify   # 미리 보기: 슬랙에 보내지 않고 터미널에만, 실행 기록도 안 남김
uv run signal --measure            # 개발용 측정: 조건이 처음 켜진 뒤 5·10·20일 수익률·적중률 표
uv run signal --measure --horizons 3,7
uv run signal --add-notice "점검 안내" --body "오전 2시부터 4시까지 쉽니다." --until 2026-12-30  # 공지를 넣음. 앱에 바로 보임 (ADR-0038)
uv run signal --notices            # 공지 목록과 번호
uv run signal --remove-notice 1    # 그 번호의 공지를 뺌
uv run signal --usage              # 사용 지표: 최근 30일의 가입·로그인·내 수치 저장·종목 조회·알림·검사 건수 (ADR-0037)
uv run signal --usage --days 7
uv run python scripts/measure_api.py  # 개발용: API 응답 시간 p50·p95 (임시 SQLite, 시세를 부르지 않음. ADR-0034)
uv run signal --sync-stocks        # 거래소별 상장 종목 목록을 받아 stocks 테이블을 새로 맞춤
uv run signal --add-alert SOXL     # 이 종목을 매일 검사에 넣음 (stocks에 있어야 함)
uv run signal --remove-alert SOXL  # 매일 검사에서 뺌
uv run signal --backfill            # 알림 요청 종목 + 차트로 처음 연 종목의 일봉 5년치를 채움 (끊기면 다시 돌리면 이어 받음)
uv run signal --backfill 005930    # 이 종목만
uv run signal --flush-views         # Redis에 쌓인 종목 상세 조회 수를 stock_view_days에 날짜별로 더함 (--once도 함)
uv run signal --collect            # 매일 수집: 최신 쪽부터, 저장된 가장 최신 거래일과 겹칠 때까지 받아 채움
```

인자 없이 실행하면 `http://127.0.0.1:8010` 에서 FastAPI가 뜬다. API 서버는 검사를 돌리지 않는다. 서버를 여러 대 띄워도 검사가 여러 번 돌지 않게 하려는 것이다. 매일 검사는 `--schedule`을 다른 터미널에 따로 띄우면 미국 정규장이 끝난 뒤인 매일 07:10(한국 시간)에 돈다. 이 시각은 시장 규칙이라서 설정값으로 빼지 않고 `services/schedule.py`의 `CHECK_AT` 상수로 두었다 ([ADR-0018](../docs/adr/0018-check-time-in-code.md)). 끄려면 Ctrl+C를 누른다.

바로 확인하려면 다른 터미널에서 아래 명령으로 호출한다. 명령은 Windows PowerShell과 Mac이 같다.

```
curl http://127.0.0.1:8010/
curl "http://127.0.0.1:8010/v1/symbols?q=삼성"
curl http://127.0.0.1:8010/v1/symbols/005930/chart
curl "http://127.0.0.1:8010/v1/symbols/005930/chart?before=2026-03-02&limit=200"
```

`GET /v1/methods`는 대표 매매법(판정 규칙이 있는 것, 지금은 후지모토)과 회원 값(`account`: 원화·달러 계좌 크기, 거래당 위험 %)의 수치 선언(종류·단위·기본값·최소·최대·선택지·관계 규칙·알림 조건)을 로그인 없이 준다. `GET·PUT /v1/me/settings/{scope}`는 로그인한 회원의 설정이다. PUT은 바꾼 값만 보내고(`overrides`), 서버가 확인한 뒤 기본값과 같은 값은 빼고 `member_settings`에 저장한다. 틀리면 422와 칸마다 문장(`problems`)을 준다. 기본값은 코드 선언에 있다 ([ADR-0028](../docs/adr/0028-member-settings-one-table.md)).

`GET /v1/symbols?q=`는 저장해 둔 `stocks`에서 찾는다(토스를 부르지 않는다). 이름·코드가 찾는 말로 시작하는 것 먼저, 그 안에서 최근 30일 종목 상세 조회 수가 많은 순, 같으면 이름순이다. 상장 폐지 종목도 같은 순서로 섞이고 `is_listed`로 구분한다. 검색·차트는 로그인 없이 부른다 ([ADR-0026](../docs/adr/0026-browse-without-login.md)). 조회 수는 차트를 처음 열 때 Redis(compose, 6380)에서 세고(같은 사람은 하루 한 번, 로그인은 회원·비로그인은 `X-Device-Id`), 하루 한 번 `stock_view_days`에 날짜별로 더한다 ([ADR-0025](../docs/adr/0025-view-count-redis.md)). Redis를 끄거나 `SIGNAL_REDIS_URL`을 비워도 검색·차트는 그대로 돈다.

`GET /v1/symbols/{symbol}/chart`는 저장한 일봉을 오래된 순으로 최근 `limit`개(기본 200, 최대 1000) 준다. 과거는 응답의 `next_before`를 `before`로 넘겨 더 받는다. `before` 날은 빼고 주므로 쪽끼리 겹치지 않고, 더 없으면 `next_before`가 `null`이다. 처음 여는 종목(저장한 일봉이 없음)만 그 요청 안에서 토스를 한 번 불러 최신 쪽을 저장한다. 그 아래 과거는 다음 `--backfill`이 채운다(`backfilled: false`). 처음 여는 종목에서 토스가 실패하면 기다리지 않고 503이다. 지표와 켜진 날(`method`)은 4단계에서 붙인다 ([ADR-0023](../docs/adr/0023-daily-candles-and-backfill.md)).

`GET /v1/app-versions/{platform}?current=1.2.3`은 앱이 켜질 때 부르는 업데이트 판정이다. `SIGNAL_ANDROID_MIN_VERSION`보다 낮으면 `required`, `SIGNAL_ANDROID_LATEST_VERSION`보다 낮으면 `recommended`, 아니면 `none`을 준다(iOS도 같다). 기본값 `0.0.0`은 막지도 알리지도 않는다. 언제 올리는지는 [ADR-0036](../docs/adr/0036-app-update-policy.md)에 있다.

`GET /v1/terms`는 이용약관 본문을 로그인 없이 준다. 본문은 `domain/accounts/terms.py` 한 곳에만 있고 초안이다. 가입 요청은 `terms_agreed: true`가 있어야 하고, 동의한 버전과 시각을 회원에 남긴다 ([ADR-0041](../docs/adr/0041-terms-of-service.md)).

`GET /v1/notices`는 지금 보이는 공지를, `GET /v1/support`는 자주 묻는 질문과 문의 메일 주소를 준다. 둘 다 로그인 없이 부른다. 문의 주소는 `SIGNAL_SUPPORT_CONTACT`이고 비우면 `SIGNAL_PRIVACY_CONTACT`를 쓴다 ([ADR-0038](../docs/adr/0038-notices-faq-contact.md)).

한 주소가 1분에 부를 수 있는 횟수는 일반 API 120번, 로그인·가입 10번이다. 넘으면 429와 `Retry-After`를 준다. Redis가 있으면 Redis에서, 없으면 그 서버의 메모리에서 센다. 서버 앞에 프록시를 두면 `SIGNAL_CLIENT_IP_HEADER`를 넣어야 주소를 제대로 가른다 ([ADR-0040](../docs/adr/0040-rate-limit.md)).

모든 응답에 보안 헤더를 붙인다(`Content-Security-Policy`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, 로그인한 요청에는 `Cache-Control: no-store`). HTTPS로 서비스할 때 `SIGNAL_HSTS=true`를 넣는다 ([ADR-0042](../docs/adr/0042-security-headers.md)).

`GET /`는 알림 요청이 있는 종목 목록과 다음 검사 시각을 돌려준다. 검사를 HTTP로 돌리던 `POST /checks`는 배치 입구를 `--once` 하나로 두려고 없앴다(2026-11-18).

`--once`는 시장(KR·US)마다 그 시장의 마지막으로 끝난 거래일 실행을 `check_runs`에 먼저 잡고, 잡은 시장만 검사한다. 같은 날 이미 성공했거나 다른 실행이 돌고 있으면 "이미 시작됐거나 끝났습니다. 건너뜁니다."를 남기고 정상 종료한다. 처음 켜진 조건은 바로 보내지 않고 `alerts`에 넣는다. 실행 상태와 같은 트랜잭션이라 "검사는 끝났는데 알림이 없음"이 생기지 않는다. 검사가 끝나면 릴레이가 큐에 안 넣은 알림의 번호를 Kafka에 넣고 `published_at`을 적는다. Kafka가 꺼져 있으면 알림은 남고 다음 `--once`나 `--relay`가 넣는다. 슬랙에 보내는 일은 따로 떠 있는 `--consume`이 하고 `sent_at`을 적는다. 소비자가 꺼져 있던 동안 쌓인 알림은 켜면 차례대로 보낸다. 같은 메시지를 다시 읽어도 `sent_at`이 차 있으면 보내지 않는다. 실패(예외, 또는 종목 하나라도 시세를 못 받음)는 `failed`로 남고 exit 1로 끝나며, 다시 `--once`를 돌리면 이어서 검사한다. 이미 넣은 알림은 중복 막기 키 `(stock_id, method, condition, 거래일)`가 막아 두 번 생기지 않는다. 30분 넘게 `running`인 행은 죽은 실행으로 보고 넘겨받는다. `--once --no-notify`는 슬랙에 보내지 않고 알림 본문을 터미널에만 출력하는 미리 보기라서 DB에 아무것도 쓰지 않는다 (조건을 고치면서 여러 번 돌려 볼 때). `--measure`는 과거 일봉으로 날마다 판정을 다시 돌려서 조건마다 "켜진 날, 처음 켜진 날, N일 뒤 적중/표본 평균 수익률"을 표로 출력한다. 산 값은 켜진 다음 날 시가, 판 값은 N일 뒤 종가로 계산한다. 사용자용 채점(plan.md 부록 A, 추후 개발)이 아니라 조건을 고칠 때 전후를 비교하려고 만든 개발용 기능이다. 포트는 `SIGNAL_PORT`로 정한다(기본 8010).

키와 웹훅 URL은 `.env`에만 둔다. `.env.example`을 복사해서 값을 채우면 되고, `.env`는 깃에 올라가지 않는다.

```
SIGNAL_MARKET_DATA=toss
SLACK_WEBHOOK_URL=
TOSSINVEST_CLIENT_ID=
TOSSINVEST_CLIENT_SECRET=
SIGNAL_PORT=8010
SIGNAL_DATABASE_URL=mysql+aiomysql://signal:signalpass@127.0.0.1:3307/signal?charset=utf8mb4
SIGNAL_KAFKA_BOOTSTRAP=127.0.0.1:9094
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
SIGNAL_PRIVACY_CONTACT=
SIGNAL_SUPPORT_CONTACT=
SIGNAL_CORS_ORIGINS=http://127.0.0.1:5173,http://localhost:5173
SIGNAL_RATE_LIMIT=120
SIGNAL_AUTH_RATE_LIMIT=10
SIGNAL_CLIENT_IP_HEADER=
SIGNAL_HSTS=false
SIGNAL_ANDROID_MIN_VERSION=0.0.0
SIGNAL_ANDROID_LATEST_VERSION=0.0.0
SIGNAL_ANDROID_STORE_URL=
SIGNAL_IOS_MIN_VERSION=0.0.0
SIGNAL_IOS_LATEST_VERSION=0.0.0
SIGNAL_IOS_STORE_URL=
```

`SIGNAL_MARKET_DATA`로 시세 출처를 고른다. 기본값은 `toss`이고 지금은 이 값만 지원한다. 다른 값을 넣으면 서버가 뜨기 전에 설정 오류로 멈춘다. 시세 어댑터를 정하는 조립 지점은 `adapters/market_data/__init__.py`의 `build_market_data` 한 곳뿐이다 ([ADR-0016](../docs/adr/0016-market-data-adapters.md)).

토스증권 허용 IP 목록에 서버를 실행하는 컴퓨터의 공인 IP가 등록되어 있어야 한다. 컴퓨터를 바꾸면 IP를 다시 등록한다.

## 종목

종목 정보는 두 곳에 나뉘어 있다 ([ADR-0022](../docs/adr/0022-stock-list-and-alert-requests.md)).

| 무엇 | 어디 | 누가 쓰나 |
| --- | --- | --- |
| 종목 목록 (상장 종목 전체의 코드·이름·거래소) | DB `stocks` 테이블. `--sync-stocks`로 토스 `GET /api/v1/stocks/all`에서 받는다 | 검색 |
| 일봉 (끝난 거래일만, 5년치) | DB `daily_candles` (`(stock_id, session_date)`로 덮어씀). 백필이 끝난 종목은 `candle_backfills`에 적어 다시 묻지 않는다. `--backfill`로 채운다 ([ADR-0023](../docs/adr/0023-daily-candles-and-backfill.md)) | 매일 검사(수집 뒤 판정), 차트 API |
| 알림 요청 (무엇을 검사하고 무엇을 알릴지) | DB `alert_requests` 테이블 (종목은 `stocks.id`로 가리킴, 매매법). `--add-alert`·`--remove-alert`로 넣고 뺀다. 회원 칸은 4~6단계에서 붙인다 | 매일 검사, `--measure`, `GET /` |

`stocks`는 상장 폐지된 종목도 지우지 않고 `is_listed`만 끈다. 티커가 바뀐 종목(FB → META)은 `isin_code`로 같은 행을 찾아 `symbol`만 고친다. 그래서 그 종목의 알림 요청이 새 티커로 이어진다. 받지 못했거나 빈 목록이 온 거래소는 건드리지 않고 어제 목록을 둔다. 배치(plan.md 12번 2-1단계)가 생기기 전까지는 손으로 돌린다.

알림 요청은 종목 목록에 있는 종목만 넣을 수 있고, 상장 폐지된 종목은 거절한다. 그래서 처음에는 `--sync-stocks`를 먼저 돌린다. 검사할 때마다 테이블을 다시 읽으므로 서버를 다시 켜지 않아도 다음 검사에 반영된다. 종목 코드는 한국은 `005930`, 미국은 `SOXL`처럼 적는다.

예전 `symbols` 테이블은 쓰지 않는다. 개발 MySQL에 남아 있으면 지워도 된다.

## 테스트

명령은 공통이다. 커밋 전에는 포맷·린트까지 돌린다 ([컨벤션 11번](../docs/conventions.md#11-커밋-전-확인)).

```text
uv run ruff format src tests
uv run ruff check --fix src tests
uv run pytest
```

### MySQL로도 테스트

테스트는 SQLite 메모리 DB로 돈다 (ADR-0017). DB마다 SQL이 다른 코드(지금은 일봉 upsert, `adapters/db/candle_repo.py`)는 같은 테스트를 Docker MySQL에도 돌려서 확인한다. 환경 변수가 없으면 MySQL 쪽은 `skipped`로 남는다. 이 테스트는 테이블을 지우고 다시 만들기 때문에 개발 DB `signal` 말고 `signal_test`를 쓴다. 이름에 `test`가 없는 DB를 주면 테스트가 거부한다.

Redis 어댑터 테스트도 같은 방식이다. `SIGNAL_TEST_REDIS_URL`(예: `redis://127.0.0.1:6380/15`)을 주면 돌고, 테스트가 그 DB를 비우므로 0번 DB는 거부한다.

처음 한 번 테스트 DB를 만든다 (`docker compose up -d` 뒤, 공통):

```text
docker exec signal-mysql sh -c 'mysql -uroot -p"$MYSQL_ROOT_PASSWORD" -e "CREATE DATABASE IF NOT EXISTS signal_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci; GRANT ALL PRIVILEGES ON signal_test.* TO \"$MYSQL_USER\"@\"%\";"'
```

돌리기:

```powershell
# Windows PowerShell
$env:SIGNAL_TEST_MYSQL_URL = "mysql+aiomysql://signal:signalpass@127.0.0.1:3307/signal_test?charset=utf8mb4"
uv run pytest -q
Remove-Item Env:SIGNAL_TEST_MYSQL_URL
```

```bash
# Mac
SIGNAL_TEST_MYSQL_URL='mysql+aiomysql://signal:signalpass@127.0.0.1:3307/signal_test?charset=utf8mb4' uv run pytest -q
```
