# 운영 안내

무슨 일이 생겼을 때 생각하지 않고 따라 하려고 적어 둔 절차다. 명령은 Windows PowerShell과 Mac이 같고, 따로 적지 않으면 `server` 폴더에서 실행한다.

- 상태: 초안 (2026-12-29). **아직 배포한 적이 없어서 로컬에서 돌리는 구성만 다룬다.** 배포, 백업·복원, 배포 되돌리기 절차는 배포 환경을 정할 때 채운다.
- 명령의 뜻과 동작 원리는 [server/README.md](../server/README.md) "실행"이 원본이다. 여기에는 **증상과 조치**만 적는다.
- 여기 적힌 절차 가운데 실제로 따라 해 본 것은 맨 아래 "따라 해 본 기록"에 남긴다.

## 1. 평소 떠 있어야 하는 것

| 무엇 | 띄우는 명령 | 살아 있는지 보는 법 |
| --- | --- | --- |
| MySQL, Kafka, Redis | `docker compose up -d` | `docker compose ps`에서 셋 다 running |
| API 서버 | `uv run signal` | `curl http://127.0.0.1:8010/`이 `"status":"ok"` |
| 스케줄러 | `uv run signal --schedule` | 매일 07:10(한국 시각) 뒤 터미널에 검사 로그 |
| 소비자 | `uv run signal --consume` | 알림이 있으면 슬랙에 도착 |

## 2. 증상별 조치

| 증상 | 먼저 볼 것 | 조치 |
| --- | --- | --- |
| 서버가 "먼저 uv run alembic upgrade head 를 실행하세요"를 남기고 꺼진다 | `uv run alembic current` | `uv run alembic upgrade head` 뒤 다시 띄운다 |
| 서버·CLI가 DB에 연결하지 못한다 | `docker compose ps`, `.env`의 `SIGNAL_DATABASE_URL` | `docker compose up -d`. 포트(기본 3307)가 다른 프로그램과 겹치는지 본다 |
| 아침에 알림이 오지 않았다 | ① 스케줄러 터미널의 로그 ② `check_runs`의 그날 행 상태 | 아래 3번 |
| 검사가 `failed`로 끝났다 | 로그의 실패 이유(시세를 못 받은 종목) | 원인을 고친 뒤 `uv run signal --once`. 이어서 검사하고, 이미 넣은 알림은 다시 생기지 않는다 |
| "이미 시작됐거나 끝났습니다. 건너뜁니다."만 나온다 | 정상이다. 그날 검사가 이미 성공했거나 다른 실행이 돌고 있다 | 할 일 없음. 30분 넘게 `running`인 행은 다음 실행이 넘겨받는다 |
| 검사는 끝났는데 슬랙에 안 왔다 | 소비자가 떠 있는지, Kafka가 떠 있는지 | Kafka를 켜고 `uv run signal --relay`, 소비자를 켠다. 쌓인 알림이 차례대로 간다 |
| 같은 알림이 두 번 왔다 | 슬랙에 보낸 직후 기록하기 전에 소비자가 죽은 경우다 (ADR-0019) | 드문 경우로 알고 둔다. 자주 나면 소비자가 왜 죽는지 본다 |
| 시세 호출이 403이다 | 토스증권 허용 IP 목록 | 지금 컴퓨터의 공인 IP를 등록한다. 컴퓨터나 네트워크를 바꾸면 다시 해야 한다 |
| 시세 호출이 429다 | 호출 한도에 걸렸다 | 기다렸다 다시 돌린다. `--backfill`은 끊기면 다시 돌리면 이어 받는다 |
| 차트를 처음 여는 종목이 503이다 | 토스 호출 실패 | 위 두 줄을 본다. 이미 받은 종목의 차트는 영향이 없다 |
| 종목 검색에 새 상장 종목이 없다 | `stocks`가 오래됐다 | `uv run signal --sync-stocks` |
| 조회 수가 세어지지 않는다 | Redis, `SIGNAL_REDIS_URL` | Redis를 켠다. 꺼져 있어도 검색과 차트는 그대로 돈다 |
| 웹에서 서버 호출이 CORS로 막힌다 | 웹의 주소와 서버 `.env`의 `SIGNAL_CORS_ORIGINS` | 웹 주소를 목록에 더하고 서버를 다시 띄운다. `*`는 받지 않는다 |
| 구글 로그인이 안 된다 | `web/.env`의 `VITE_GOOGLE_CLIENT_ID`, 서버 `.env`의 `GOOGLE_CLIENT_ID`·`GOOGLE_CLIENT_SECRET`, 구글 클라우드의 승인된 원본 | 셋이 같은 클라이언트를 가리키게 맞춘다 |

## 3. 아침 알림이 오지 않았을 때

1. 스케줄러 터미널을 본다. 꺼져 있었으면 `uv run signal --once`로 지금 돌린다.
2. 검사 로그가 `failed`면 이유를 고치고 `uv run signal --once`를 다시 돌린다.
3. 검사가 성공했는데 알림이 없으면, 그날 조건이 처음 켜진 종목이 없는 것이다. `uv run signal --once --no-notify`로 본문이 나오는지 본다(DB에 아무것도 쓰지 않는다).
4. 알림이 `alerts`에 있는데 슬랙에 없으면 `uv run signal --relay` 뒤 소비자가 떠 있는지 본다.
5. 확인: 슬랙에 도착했고, 다시 `--once`를 돌리면 "건너뜁니다"가 나온다.

## 4. DB 스키마를 바꿀 때와 되돌릴 때

1. `tables.py`를 고치고 `uv run alembic revision --autogenerate -m "설명"`으로 초안을 만든다. 초안을 읽고 고친다.
2. `uv run alembic upgrade head`로 적용하고 `uv run pytest -q`를 돌린다.
3. 되돌릴 때: `uv run alembic downgrade -1`. 마이그레이션마다 되돌리기가 들어 있다.
4. 열이나 테이블을 지우는 마이그레이션은 되돌려도 **데이터는 돌아오지 않는다.** 적용하기 전에 5번의 백업을 먼저 한다.

## 5. 백업과 복원 (아직 없음)

정해진 절차가 없다. 배포 환경을 정할 때 다음을 채운다.

- 얼마까지 잃어도 되는지, 얼마 안에 되살려야 하는지
- 자동 백업 주기와 보관 위치
- 복원 명령과, 복원해 본 날짜

그때까지 로컬 개발 DB를 지키려면 스키마를 바꾸기 전에 `docker exec signal-mysql`로 `mysqldump`를 받아 둔다. 이 명령은 아직 따라 해 보지 않았다.

## 6. 키가 샜을 때

1. 샌 키를 발급한 곳에서 **먼저 폐기**하고 새로 발급한다: 토스증권(클라이언트 ID·시크릿), 구글 클라우드(클라이언트 시크릿), 슬랙(웹훅 주소).
2. `.env`를 새 값으로 바꾸고 서버, 스케줄러, 소비자를 다시 띄운다.
3. 저장소에 올라갔다면 지우는 것으로 끝나지 않는다. 이력에 남으므로 1번이 먼저다.
4. 확인: `curl http://127.0.0.1:8010/`, `uv run signal --once --no-notify`, 웹에서 구글 로그인.

## 7. 옛 앱을 막거나 새 버전을 알릴 때

정책은 [ADR-0036](adr/0036-app-update-policy.md)이 원본이다. 강제 업데이트는 보안 문제, 데이터를 망가뜨리는 버그, 서버 API를 맞출 수 없을 때만 한다.

1. 새 버전이 스토어에서 **실제로 받아지는지** 먼저 확인한다. 이 순서가 바뀌면 아무도 앱을 쓸 수 없다.
2. 새 버전을 알리기만 하려면 `.env`의 `SIGNAL_ANDROID_LATEST_VERSION`(iOS는 `SIGNAL_IOS_LATEST_VERSION`)을 올린다.
3. 옛 버전을 막으려면 `SIGNAL_ANDROID_MIN_VERSION`(iOS는 `SIGNAL_IOS_MIN_VERSION`)을 올린다. 플랫폼마다 따로 올린다.
4. 서버를 다시 띄운다. 값이 `1.2.3` 모양이 아니면 서버가 뜨지 않는다.
5. 확인: `curl "http://127.0.0.1:8010/v1/app-versions/android?current=막으려는버전"`이 `"update":"required"`를 주고, 새 버전을 넣으면 `"none"`을 준다.
6. 잘못 막았으면 값을 되돌리고 서버를 다시 띄운다. 앱은 다음에 켤 때 풀린다.

## 8. CI가 실패할 때

| 실패한 단계 | 조치 |
| --- | --- |
| 포맷 확인 | 로컬에서 [conventions.md 11번](conventions.md#11-커밋-전-확인)의 포맷 명령을 돌려 다시 올린다 |
| 테스트 | 로컬에서 같은 명령으로 재현한다. MySQL·Redis에서만 실패하면 [server/README.md](../server/README.md) "MySQL로도 테스트"대로 돌린다 |
| 의존성 취약점 검사 | 경고가 난 패키지를 고친 버전으로 올린다. 서버는 `uv lock --upgrade-package 이름`, 웹은 `npm audit fix`. 올린 뒤 테스트를 돌린다 |
| 매주 실행만 실패 | 코드는 그대로인데 새 취약점이 공개된 것이다. 위와 같다 |

## 따라 해 본 기록

| 날짜 | 절차 | 결과 |
| --- | --- | --- |
| 2026-12-29 | 7번 5단계: 임시 서버에 최소·최신 버전을 세 가지로 넣고 `curl`과 앱의 HTTP 클라이언트로 호출 | `required`, `recommended`, `none`이 값대로 나옴 |
| 2026-12-29 | 8번 의존성 취약점 검사 (vite, dnspython, opentelemetry) | 패치 버전으로 올려 0건, 테스트 통과 |
