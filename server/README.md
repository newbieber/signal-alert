# signal

여러 사람이 웹이나 앱에서 종목을 즐겨찾기하고, 그 종목이 정한 매매법에 맞으면 알람을 보내는 서버다. 주문은 내지 않는다.

웹은 [`../web`](../web), 앱은 [`../app`](../app)이다. 둘 다 이 서버의 `GET /`를 본다. 검사와 슬랙 알림도 이 서버가 한다.

## 지금 되는 것

데이터베이스 `symbols` 테이블의 한국·미국 종목 **끝난 일봉**을 하루 한 번 본다. 테이블이 비어 있으면 `symbols.txt`를 한 번 넣는다. 조건마다 어제 봉까지로 한 번 더 판정해, **어제는 꺼져 있다가 오늘 켜진** 조건만 `#signal`에 글을 따로 보낸다. 어제도 켜져 있던 조건은 터미널에 "계속 켜짐"으로만 남긴다. 그래서 과거 알림을 DB에 기억하지 않아도 같은 알림이 매일 반복되지 않는다.

시세는 토스증권 Open API의 일봉이다. 수정주가를 쓴다. 한 번에 200개라서 RSI, MACD, 일목에 필요한 날이 들어간다. 주문 API는 호출하지 않는다.

판정은 끝난 거래일로 한다. 한국은 15:30, 미국은 뉴욕 16:00 이후의 평일이다. 그 시각 전의 봉은 판정에서 빼고, 그 봉의 가격은 메시지에 `오늘 봉 … (마감 전)`으로 적는다. 휴장일 달력은 없다. 휴장에는 마지막으로 끝난 거래일을 다시 본다.

종목 선정(매출·이익·배당)은 하지 않는다. 알림은 단계를 나누지 않고 조건이 켜진 사실만 보낸다. 1:2:6 분할 매수는 나중 기능인 채점의 규칙 초안에 있다 ([plan.md 부록 A](../plan.md#부록-a-채점-규칙-초안)).

## 정해 두었고, 아직 없는 것

가입은 구글 계정만 실제로 받는다. 비밀번호 칸은 만들지 않는다. 사람 구분은 공급자 이름과 그 공급자가 준 번호다. 예를 들면 `google`과 구글이 준 사용자 번호. 나머지 공급자 버튼은 보이기만 하고, 그 정보는 받지 않는다.

버튼 순서는 기기 설정의 **지역**으로 정한다. 언어가 영어라도 지역이 한국이면 한국 순서를 쓴다. 구글을 맨 앞에 둔다.

| 지역 | 버튼 순서 |
| --- | --- |
| 한국 | 구글, 애플, 카카오, 네이버 |
| 일본 | 구글, 애플, 라인, 야후재팬 |
| 대만·태국 | 구글, 애플, 라인 |
| 중국 | 위챗, 애플 |
| 그 밖 | 구글, 애플 |

처음 실제로 연결할 공급자는 구글이다. 아이폰에서 다른 소셜 로그인을 넣으면 애플 로그인도 같이 보여 준다. 순서를 정하는 코드는 `accounts/login_providers.py`다.

즐겨찾기와 매매법은 사람마다 따로 둔다. 알람 채널도 사람마다 고르게 넓힐 예정이다. 그때까지 알람은 슬랙 한 곳으로 보내고, 여러 사람이 생기면 글에 누구의 종목인지 적는다.

매매법은 당분간 아래 후지모토 방식만 둔다.

## 조건

기간은 RSI 14, MACD 12·26·9, 일목 9·26·52.

| 순서 | 매수 | 매도 |
| --- | --- | --- |
| RSI | 30 이하 | 70 이상 |
| MACD | 선이 시그널 위이고, 어제 선보다 높음 | 선이 어제보다 낮고, 시그널이 선 위 |
| 일목 | 삼역호전 | 없음 |

삼역호전은 같은 봉에서 세 가지가 같이 성립할 때다. 전환선이 기준선보다 위이고, 종가가 구름 상단보다 위이고, 오늘 종가가 26일 전 고가보다 위다. 오늘 자리에 그려진 구름은 26일 전에 계산된 선행스팬이다.

## 스택

고른 것은 각 칸에서 하나다.

| 칸 | 쓰는 것 |
| --- | --- |
| 프레임워크 | FastAPI. 비동기로 포트를 열고 `/docs`에 API 문서가 생긴다. |
| 검증 | Pydantic v2. 환경 변수와 HTTP 응답을 검사한다. |
| 저장 | SQLAlchemy 2.0 비동기. 개발 DB는 Docker MySQL 8.4(`aiomysql`), 테스트는 SQLite 메모리 DB ([ADR-0017](../docs/adr/0017-mysql-for-development.md)). |
| 작업 | Taskiq. 매일 확인과 `POST /checks`가 같은 작업을 실행한다. 브로커는 프로세스 안 메모리라 지금은 함수 호출과 같다 ([ADR-0002](../docs/adr/0002-server-architecture.md) "다시 볼 때"). |
| 바깥 HTTP | httpx 비동기. 토스, 슬랙, 구글 모두 같다. 구현은 `http` 인자로 클라이언트를 받아 테스트가 가짜를 넣는다. |
| 의존성 | FastAPI `Depends`. 세션은 요청마다 열고 닫는다. |
| 포맷·린트 | ruff. 설정은 `pyproject.toml`의 `[tool.ruff]`, 규칙은 [컨벤션](../docs/conventions.md) ([ADR-0008](../docs/adr/0008-conventions.md)). |

## 폴더

패키지마다 맡는 일은 [`docs/project.md`](docs/project.md)에 있다. 근거는 각 `__init__.py`다. 그림과 흐름은 [`docs/architecture.md`](docs/architecture.md), 결정 기록은 [ADR-0002](../docs/adr/0002-server-architecture.md)다.

코드는 `src/signals/` 아래에 있고, 테스트는 `tests/`에 있다. 테스트는 `uv sync`로 설치된 패키지를 불러온다. 한 폴더는 한 가지 일만 한다.

| 층 | 폴더 | 하는 일 |
| --- | --- | --- |
| 설정 | `core` | 환경 변수, DB 엔진. |
| 도메인 | `domain` | 봉, 지표, 매매법, 로그인 버튼 순서. FastAPI와 SQLAlchemy를 모른다. 매매법은 바꿀 수 있는 수치와 조건을 선언하고 판정 결과를 구조(`Evaluation`)로 돌려준다. 글의 틀(지표 읽기 `Indicator.reading`, 조건 설명 `Condition.detail`)도 매매법이 선언하고, `checking/report.py`는 그 틀에 숫자를 넣고 종목·날짜·종가만 붙인다. 매매법이 늘어도 report.py는 그대로다. |
| 모양 | `services/ports.py` | 모양(Protocol) 다섯 개. `SymbolRepository`, `AccountRepository`, `IdentitySource`, `MarketDataSource`, `Notifier`. |
| 어댑터 | `adapters` | 그 모양의 구현. `db/`(SQLAlchemy 저장소·테이블), `market_data/`(토스), `identity/`(구글), `notify/`(슬랙·터미널) ([ADR-0020](../docs/adr/0020-adapters-and-ports.md)). |
| 서비스 | `services` | 종목을 읽어 검사하고 알림을 보내고, 매일 시각에 작업을 넣는다. 저장소와 바깥 출처는 `ports.py`의 모양으로만 안다. 어느 구현을 쓸지는 `create_app`·`cli`·`tasks`가 정해 넘긴다. 테스트가 import를 허용 목록(표준 라이브러리 + `signals.core`·`domain`·`services`)으로 검사한다. |
| API | `api/v1` | HTTP 응답 형식과 경로. |

`domain/checking` 그룹 순서는 `breakout`, `chart`, `structure`, `scale`, `quant`, `wave`, `macro`다. 사람마다 파일이 하나다. 계산이 들어 있는 파일은 `chart/fujimoto.py`뿐이고, 수치 기본값(RSI 14·30·70, MACD 12·26·9, 일목 9·26·52)과 조건 다섯 개를 그 파일이 선언한다. 지금 검사는 모두 기본값으로 돈다. 실적·자산으로 고르는 가치 공식은 여기 없다. `tasks.py`는 Taskiq 작업이고, `cli.py`가 서버를 띄운다.

로그인·회원가입 화면은 웹과 앱에 있다. 구글 인증 코드를 서버가 확인하고, 세션 토큰은 해시만 저장한다. 열람·정정·처리정지·탈퇴는 로그인한 뒤 `/v1/accounts/me`에서 한다. 처리방침은 `GET /v1/privacy`다. 조건은 [`../accounts-privacy.md`](../accounts-privacy.md)다. 즐겨찾기 화면은 없다. 사람별 알림이 생기면 `alerts_allowed`가 처리정지를 따른다. 그 화면이 생겨도 시세와 판정은 지금 폴더를 부른다.

## 실행

명령은 Windows PowerShell과 Mac이 같다. `server` 폴더에서 실행한다.

먼저 개발 DB(MySQL)를 띄운다. Docker Desktop이 켜져 있어야 한다.

```
docker compose up -d     # MySQL 8.4, 127.0.0.1:3307. 처음 한 번은 준비에 30초쯤 걸린다
docker compose ps        # STATUS가 healthy면 준비됨
docker compose down      # 끌 때. 데이터는 볼륨 mysql-data에 남는다
```

테이블은 서버가 처음 뜰 때 만든다. Docker 없이 돌리려면 `.env`의 `SIGNAL_DATABASE_URL`을 `sqlite+aiosqlite:///signal.db`로 바꾼다.

```
uv sync
uv run signal
uv run signal --once
uv run signal --once --no-notify   # 슬랙에 보내지 않고 터미널에만
uv run signal --measure            # 개발용 측정: 조건이 처음 켜진 뒤 5·10·20일 수익률·적중률 표
uv run signal --measure --horizons 3,7
```

인자 없이 실행하면 `http://127.0.0.1:8010` 에서 FastAPI가 뜬다. 켜자마자 슬랙을 보내지 않는다. 매일 07:10(한국 시간)에 확인하고, 그 시각은 미국 정규장이 끝난 뒤다. 이 시각은 시장 규칙이라 설정이 아니라 `services/schedule.py`의 `CHECK_AT` 상수다 ([ADR-0018](../docs/adr/0018-check-time-in-code.md)). 끄려면 Ctrl+C.

지금 바로 보려면 다른 터미널에서 다음을 호출한다. 명령은 Windows PowerShell과 Mac이 같다.

```
curl http://127.0.0.1:8010/
curl -X POST http://127.0.0.1:8010/checks
```

`GET /`는 종목과 다음 확인 시각이다. `POST /checks`는 검사를 실행하고, 터미널에 찍히는 문장을 JSON으로 돌려준다. 조건이 켜지면 슬랙도 간다. `--once`는 서버 없이 그 검사만 한 번 한다. `--once --no-notify`는 슬랙에 보내지 않고 알림 본문을 터미널에만 적는다 (조건을 고치면서 돌려 볼 때). `--measure`는 과거 일봉으로 날마다 판정을 다시 돌려 조건마다 "켜진 날, 처음 켜진 날, N일 뒤 적중/표본 평균 수익률"을 표로 찍는다. 산 값은 켜진 다음 날 시가, 판 값은 N일 뒤 종가다. 사용자용 채점(plan.md 부록 A, 추후 개발)이 아니라 조건을 고칠 때 전후를 비교하는 개발용이다. 포트는 `SIGNAL_PORT`(기본 8010)이다.

키와 웹훅 주소는 `.env`에만 둔다. `.env.example`을 복사해 값을 채운다. `.env`는 깃에 올라가지 않는다.

```
SIGNAL_MARKET_DATA=toss
SLACK_WEBHOOK_URL=
TOSSINVEST_CLIENT_ID=
TOSSINVEST_CLIENT_SECRET=
SIGNAL_PORT=8010
SIGNAL_DATABASE_URL=mysql+aiomysql://signal:signalpass@127.0.0.1:3307/signal?charset=utf8mb4
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
SIGNAL_PRIVACY_CONTACT=
```

`SIGNAL_MARKET_DATA`는 시세 출처다. 기본 `toss`이고 지금은 이 값만 된다. 다른 값을 넣으면 서버가 뜨기 전에 설정 오류로 멈춘다. 출처를 고르는 곳은 `adapters/market_data/__init__.py`의 `build_market_data` 하나다 ([ADR-0016](../docs/adr/0016-market-data-adapters.md)).

토스증권 허용 IP에 이 컴퓨터를 실행하는 곳의 공인 IP가 있어야 한다. 컴퓨터를 바꾸면 IP를 다시 등록한다.

## 종목

처음 실행할 때 `symbols` 테이블이 비어 있으면 `symbols.txt`를 넣는다. 한국은 `005930`, 미국은 `SOXL`이다. `#`으로 시작하는 줄은 무시한다. 그다음부터는 테이블이 기준이다.

## 테스트

명령은 공통이다. 커밋 전에는 포맷·린트까지 돌린다 ([컨벤션 11번](../docs/conventions.md#11-커밋-전-확인)).

```text
uv run ruff format src tests
uv run ruff check --fix src tests
uv run pytest
```
