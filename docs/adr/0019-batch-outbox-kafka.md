# ADR-0019: 매일 검사는 API 서버에서 떼어 낸 배치로, 알림은 Outbox + Kafka로 — 종목 검색(2단계) 뒤에 만든다

> (선택) English one-liner:

- 상태: 결정됨 (아직 만들지 않음)
- 날짜: 2026-11-10
- 관련: [ADR-0002](0002-server-architecture.md) "다시 볼 때"의 작업 실행, [ADR-0004](0004-build-order-screens-first.md) 만드는 순서, [ADR-0015](0015-realtime-readiness.md) 3번 중복 막기 키·4번 검사 흐름, [ADR-0017](0017-mysql-for-development.md) MySQL, [ADR-0018](0018-check-time-in-code.md) 검사 시각, agent-lab [ADR-0006](../../../agent-lab/docs/adr/0006-queue-and-outbox.md) Kafka + Outbox, 면접 노트 `notes/interview/signal-batch-scheduling.md`

## 맥락

사용자 지적 (2026-11-10): "사실 이건 배치성 코드인데.." 그때 매일 검사는 API 서버 프로세스 안에서 돌았다 (`api/app.py` lifespan → `schedule_loop` → 07:10 → `run_daily_check`, Taskiq `InMemoryBroker(await_inplace=True)` = 함수 호출).

그 구조의 문제 (면접 노트 Q1, 사용자 답 포함):

1. API 서버가 2대면 일정 루프도 2개라 검사가 두 번 돌고 알림이 두 번 간다. 시세 호출도 두 배다.
2. 배치를 1대로 두면, 재시작하는 날 그날 검사를 건너뛰고, 그 1대가 죽으면 대신할 곳이 없다(단일 장애점).
3. 건너뛴 날을 다시 돌리거나 실패를 재시도하면 1대여도 두 번 돈다. 대수를 줄여도 중복은 남는다.
4. 판정 결과를 저장하는 일과 알림을 보내는 일이 한 함수에 붙어 있어, 하나만 성공하면 기록과 실제가 어긋난다. 보내기(슬랙, 나중 FCM)가 느리면 검사 전체가 늦어진다.

사용자는 Outbox + Kafka/Redis 큐를 제안했다. 정리하면 Outbox·큐로 풀리는 건 4번이고, 1~3번은 "한 번만 시작"(유일 제약·락)과 "몇 번 돌아도 효과는 한 번"(멱등)으로 풀어야 한다. 그래서 둘 다 필요하다.

## 선택지

### 검사를 누가 시작하나

| | 방법 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| A | 지금처럼 API 서버 안 일정 루프 | 프로세스 하나 | 위 1~3번 |
| B | **API 서버에서는 일정을 돌리지 않는다. 배치 입구(`--once`) 하나를 서버 밖 스케줄러가 부른다** | API와 배치가 서로를 늦추지 않는다. 다시 돌리기·수동 실행도 같은 입구를 쓴다 | 띄울 프로세스가 늘어난다 |

### 두 번 시작을 어떻게 막나

| | 방법 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| C | 배치 서버를 1대만 | 단순 | 재시작·재시도·수동 실행에서 중복이 다시 생긴다 |
| D | **`check_runs(market, session_date)` 유일 제약. 먼저 넣은 쪽만 진행** | DB 하나로 막는다. 기록이 남아 "놓친 날"도 찾을 수 있다 | 실패한 실행을 다시 돌릴 규칙(상태 칸)이 필요하다 |
| E | Redis 락 (`SET NX EX`) | 빠르다 | 띄울 Redis가 하나 늘어난다. 락이 풀리면 기록이 남지 않는다 |

### 알림을 어떻게 보내나

| | 방법 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| F | 검사 함수 안에서 바로 보냄 (지금) | 단순 | 위 4번 |
| G | Outbox + 폴링 릴레이가 바로 보냄 (브로커 없음) | 정합성·재시도. 프로세스 하나 덜 | 보내는 곳이 늘면 릴레이가 커진다 |
| H | **Outbox + 릴레이 → Kafka → 소비자가 보냄** | 생산과 소비가 나뉜다. 보내는 곳(슬랙·FCM·이메일)마다 소비자. 실시간(ADR-0015)으로 갈 때 그대로 쓴다. agent-lab 4주차에서 배운 것을 실서비스에 쓴다 | Kafka를 띄우고 지켜봐야 한다. AWS에서는 브로커가 늘 떠 있는 비용 |

### 언제 만드나

| | 시점 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| I | 지금 바로 | 기반이 먼저 선다 | ADR-0004 순서(화면 먼저)를 거스른다 |
| J | **2단계(종목 검색) 끝난 뒤, 3단계(`daily_candles`) 전** | 화면 순서를 지키고, 3단계 테이블보다 Alembic이 먼저 들어간다 | 그때까지 지금 구조로 간다 |

## 결정

B, D, H, J. 사용자가 순서는 J, Kafka는 지금 단계에서 넣기로 정했다(G가 아니라 H). 코드는 Claude가 작성한다.

만들 때의 구조:

```
[스케줄러] 07:10 Asia/Seoul
   → uv run signal --once            (배치 입구 하나. 수동 실행·다시 돌리기도 이것)
   → check_runs에 (market, session_date) 넣기. 유일 제약에 걸리면 끝 (이미 돌았음)
   → 시세 받기 → 판정
   → 판정 결과 + alerts 행(outbox)을 한 트랜잭션에 저장
        alerts 유일 제약: (member_id, symbol, method, condition, dedupe_key)  (ADR-0015 3번)
[릴레이]   alerts에서 발행 안 된 행 → Kafka 토픽에 발행 → published_at 기록
[소비자]   Kafka → 슬랙 (7단계부터 FCM). sent_at IS NULL일 때만 보내고 기록 (멱등)
```

- 순서: Alembic(ADR-0002 4번) → 배치 입구 정리·`check_runs` → `alerts` outbox → 릴레이 → Kafka → 소비자.
- 스케줄러: 로컬은 Python 스케줄러 프로세스 하나(OS 스케줄러는 Windows·Mac이 달라 쓰지 않음). AWS는 EventBridge Scheduler(cron + 시간대)가 ECS 작업으로 `--once`를 부른다. 이때 검사 시각은 스케줄러 설정에 들어가고, ADR-0018의 `CHECK_AT`은 로컬 스케줄러 기본값으로만 남는다.
- Kafka: 로컬은 Docker `apache/kafka`(KRaft, 컨테이너 하나). agent-lab이 9092를 쓰므로 signal은 다른 포트를 쓴다. 클라이언트는 agent-lab과 같은 `confluent-kafka`. → 2026-11-19 `apache/kafka:4.1.0`, 호스트 포트 9094, `confluent-kafka` 2.16 (아래 "만든 것 (2026-11-19)").
- Taskiq `InMemoryBroker`는 실제로 하는 일이 없어서 걷어낸다 (ADR-0002 맥락 4번).
- Redis는 이 결정에서 쓰지 않는다. 중복 시작은 DB 유일 제약이 막는다.

## 이유

> 07:10 중복 실행은 `check_runs`의 유일 제약이 막고, Outbox와 Kafka는 저장된 알림을 빠짐없이 전달하는 도구다. Kafka로 생산과 소비를 나누면, 보내는 곳(슬랙 → FCM·이메일)이 늘어도 소비자만 더하면 되고 릴레이 코드는 고치지 않아도 된다. 회원 1명에 알림이 적은 지금 바꾸는 것이 가장 싸다. 나중에 바꾸면 쌓인 알림과 운영 중인 서비스를 건드려야 한다.
>
> (2026-11-19 사용자 작성, 문장은 코치와 다듬음)

## 트레이드오프

### 얻는 것

> - 보내는 곳이 늘어도 릴레이는 그대로 두고 소비자만 더한다.
> - 알림이 빠지지 않는다. Kafka가 꺼져 있으면 `alerts`에 남고, 소비자가 꺼져 있으면 토픽에 남는다.
> - 같은 메시지를 다시 읽어도 `sent_at`이 막아 두 번 가지 않는다. 두 번 가는 경우는 슬랙에 보낸 뒤 `sent_at`을 적기 전에 죽을 때 하나뿐이다. (실측: 20건 다시 읽힘 → 더 간 글 0)

### 잃는 것

> - 띄워야 할 것이 늘어 운영 비용이 오른다. 로컬 프로세스 3개(API 서버·스케줄러·소비자), 컨테이너 2개(MySQL·Kafka). AWS에서는 브로커가 늘 떠 있는 비용이 든다(금액은 9주차에 잰다).
> - 소비자가 DB에 기댄다. DB가 죽으면 슬랙이 살아 있어도 보내지 못한다.
>
> (2026-11-19 사용자 작성, 문장은 코치와 다듬음)

## 다시 볼 때

- **2단계가 끝났을 때.** 이 ADR대로 시작한다. 시작 전에 `check_runs` 상태 칸(실행 중·성공·실패)과 실패한 날을 다시 돌리는 규칙을 정한다. → 2026-11-18 정하고 만듦 (아래 "만든 것").
- **`alerts` outbox가 생길 때.** 지금은 일부 종목만 시세를 못 받으면 succeeded로 둔다(다시 돌리면 다른 종목 알림이 두 번 가므로). 중복 막기 키가 생기면 일부 실패도 failed로 두고 다시 돌릴 수 있는지 본다. → 2026-11-18 `alerts`와 같이 바꿈: 종목 하나라도 시세를 못 받으면 failed. 다시 돌려도 이미 넣은 알림은 중복 막기 키가 막는다.
- **Kafka를 붙일 때.** 릴레이(`services/relay_service.py`)가 보내는 곳만 `Notifier`에서 Kafka 발행으로 바뀐다. 슬랙은 소비자가 보내고 `sent_at`을 기록한다. 그때 상장 폐지된 종목의 요청이 매일 failed를 만드는지도 본다(요청은 상장 폐지돼도 남는다, ADR-0022). → 2026-11-19 만듦. 상장 폐지 종목 확인은 아직 못 했다(개발 DB에 요청이 없음). 회원별 검사 때 다시 본다.

## 만든 것 (2026-11-18)

배치 입구와 `check_runs`. 설계는 면접 노트 Q3~Q4-1에서 사용자와 같이 정했다.

- **`check_runs`** (`adapters/db/tables.py`, 마이그레이션 `df74c86defa8`): `id`, `market`(KR·US, CHECK), `session_date`, `status`(running·succeeded·failed, CHECK), `started_at`, `finished_at`. `(market, session_date)` 유일 제약. 한 행은 "이 시장의 이 거래일 검사를 한 번 돌렸다"이고, 종목·회원 칸은 없다. 받을 사람은 `alerts`가 가진다.
- **잡기** (`adapters/db/check_run_repo.py` `claim`): SELECT로 먼저 보지 않고 바로 INSERT한다. 유일 제약 위반이면 조건부 UPDATE 한 문장(`status='failed'` 또는 `status='running' AND started_at < 지금-30분`)으로 넘겨받고, 고친 행 수가 1일 때만 진행한다. 개발 MySQL에서 동시에 두 번 잡아 한쪽만 이기는 것을 확인했다.
- **끝내기** (`finish`): `started_at`이 내가 적은 값일 때만 고친다. 오래 걸려 다른 실행이 넘겨받았으면 덮지 않는다.
- **규칙** (`domain/checking/check_run.py`, `services/check_service.py` `execute_daily_check`): 시장마다 그 시장의 마지막으로 끝난 거래일로 잡는다. 못 잡으면 "이미 시작됨"으로 정상 종료(exit 0, 장애가 아님). 예외가 나거나 그 시장 시세를 하나도 못 받으면 failed + exit 1. 30분 넘은 running은 죽은 실행으로 본다(`STALE_AFTER`).
- **입구**: `uv run signal --once`. 로컬 스케줄러는 `uv run signal --schedule`(`services/schedule.py`의 `schedule_loop`가 07:10에 `--once`와 같은 함수를 부른다. 한 번 실패해도 다음 날을 기다린다). `--once --no-notify`는 미리 보기라 기록을 남기지 않는다.
- **걷어 낸 것**: API 서버 lifespan의 일정 루프, `tasks.py`(Taskiq `InMemoryBroker`)와 `taskiq` 의존성, `POST /checks`(입구를 하나로). `GET /`의 `run_at`·`next_run`은 로컬 스케줄러 기본 시각으로 남겼다.

`alerts` outbox와 릴레이 (같은 날 이어서). 설계는 면접 노트 Q4-1·Q5·Q5-1.

- **`alerts`** (마이그레이션 `e18d0453ba7c`): `id`, `stock_id`(FK), `method`, `condition`, `dedupe_key`(일봉은 판정한 거래일 ISO), `text`(보낼 글. 그때의 지표 값이 들어 있어 "왜 왔지?"의 근거), `check_run_id`(FK, 어느 실행에서 나왔나. 중복 판단에는 쓰지 않음), `fired_at`, `published_at`(비면 안 보냄). 유일 제약 `(stock_id, method, condition, dedupe_key)`. **사용자 결정 (2026-11-18)**: `member_id`는 지금 넣지 않고 회원별 검사 때 마이그레이션으로 넣는다 (nullable로 미리 넣으면 NULL끼리는 같다고 보지 않아 유일 제약이 중복을 못 막는다).
- **판정 결과는 저장하지 않는다.** 같은 일봉이면 언제 다시 돌려도 같고(일봉은 3단계 `daily_candles`), 켜진 것은 `alerts`에 남는다. 켜지지 않은 날까지의 판정 이력은 차트·채점 때 필요하면 만든다.
- **검사는 보내지 않는다.** `run_once`는 보낼 알림(`PendingAlert`)만 만들고, `check_runs.complete`가 알림 행 넣기와 상태 고치기를 **한 트랜잭션**에 한다. 상태부터 고쳐서(넘겨받혔으면 0행 → 되돌림) 알림 행은 한 행씩 세이브포인트로 넣는다. 중복 막기 키에 걸린 행만 건너뛴다.
- **릴레이** (`services/relay_service.py`, `SqlAlchemyAlertOutbox.publish_next`): 안 보낸 가장 오래된 행을 `SELECT ... FOR UPDATE SKIP LOCKED`로 잠그고, 보낸 뒤 `published_at`을 적고 커밋한다. 보내기가 실패하면 되돌리고 멈춘다(다음 실행이 보낸다). 보낸 뒤 기록 전에 죽으면 한 번 더 간다(at-least-once). 개발 MySQL에서 릴레이 둘을 동시에 돌려 4건이 겹치지 않고 한 번씩만 나가는 것을 확인했다.
- **입구**: `--once`가 검사 뒤 릴레이까지 한다. `--relay`는 남은 알림만 보낸다. 지금 릴레이가 보내는 곳은 `Notifier`(슬랙)이고, Kafka를 붙이면 이 자리가 바뀐다.
- **AWS로 올릴 때 (9주차).** Kafka(MSK)를 유지할지 SQS로 바꿀지 월 비용과 운영 부담을 보고 정한다. 바꾸더라도 릴레이의 발행 대상만 바뀌어야 한다.
- **실시간으로 갈 때 (ADR-0015).** 검사 시작이 "07:10 한 번"에서 "새 봉마다"로 바뀌고, `check_runs`의 키도 거래일에서 `(market, interval, 봉 시작 시각)`으로 바뀐다. `interval`이 없으면 같은 시각의 일봉 검사와 1분봉 검사 중 하나가 막힌다 (면접 노트 Q7).

## 만든 것 (2026-11-19)

Kafka와 소비자. 설계는 면접 노트 Q8·Q9에서 사용자와 같이 정했다.

```
[릴레이]   alerts에서 published_at이 빈 행 → Kafka signal.alerts에 {"alert_id": N} → published_at 기록
[소비자]   Kafka에서 읽기 → alerts 행을 잠그고 sent_at이 비었으면 슬랙 → sent_at 기록 → 오프셋 커밋
```

- **사용자 결정: 메시지에는 번호만 담는다 (Q8).** 소비자는 어차피 `sent_at`을 적으려고 DB를 만지므로, "DB 없이 보낼 수 있다"는 문장 전체 담기의 장점이 signal에는 없다. 번호만 담으면 보내기 직전의 행을 읽고, 메시지 모양이 계약으로 굳을 일도 적다. 모양은 `domain/checking/alert.py`의 `encode_alert_message`·`decode_alert_message` 한 곳에서 정한다.
- **사용자 결정: 오프셋은 맨 뒤에 커밋한다 (Q9).** 읽자마자 커밋하면 보내기 전에 죽었을 때 그 알림이 빠진다. 맨 뒤에 커밋하면 "보낸 뒤 `sent_at` 전"에 죽을 때만 한 번 더 간다(at-least-once, 릴레이와 같은 선택). "`sent_at` 뒤 커밋 전"에 죽으면 다시 읽어도 `sent_at`이 막는다.
- **`alerts.sent_at`** (마이그레이션 `85a26ef4c73a`): 비면 슬랙에 안 보냄. 이 마이그레이션 전에 `published_at`이 찬 행은 옛 릴레이가 슬랙에 바로 보낸 것이라 `sent_at`을 같은 값으로 채운다.
- **릴레이** (`services/relay_service.py`): 보내는 곳이 `Notifier`에서 `AlertPublisher`(포트)로 바뀌었다. Kafka 구현체는 `acks=all`, `enable.idempotence=True`로 브로커가 받았다고 답한 뒤에만 `published_at`을 적는다. Kafka가 꺼져 있으면 10초 뒤 실패로 끝나고 알림은 `alerts`에 남는다(`--once`는 검사까지 하고 exit 1).
- **소비자** (`services/consumer_service.py`, `uv run signal --consume`): `SqlAlchemyAlertOutbox.deliver`가 그 행을 `SELECT ... FOR UPDATE`로 잠그고(건너뛰지 않고 기다림) `sent_at`이 빌 때만 보낸다. 슬랙이 실패하면 다음 메시지로 넘어가지 않고 1·2·5·10·30초 간격으로 같은 메시지를 다시 보낸다. 읽을 수 없는 메시지와 없는 번호는 기록하고 넘어간다(계속 붙잡으면 뒤 메시지가 막힌다). 실패 메시지를 따로 모으는 DLQ는 아직 없다.
- **토픽** (`adapters/queue/kafka.py`): `signal.alerts` 하나, 파티션 하나, 소비자 그룹 `signal-alert-sender`. 브로커의 토픽 자동 생성은 끄고 앱이 시작할 때 만든다(오타 난 이름으로 토픽이 생기지 않게). 파티션이 하나라 소비자를 둘 띄워도 하나만 일한다. 늘리려면 파티션과 메시지 키(예: 회원 번호)를 같이 정한다.
- **끄기**: SIGTERM을 받으면 지금 메시지까지 끝내고 소비자 그룹에서 나간다고 알린다. 알리지 않고 죽으면 Kafka가 세션 타임아웃(45초) 동안 파티션을 죽은 소비자에게 쥐여 둬서, 다시 켠 소비자가 그동안 못 읽는다. Windows는 이 신호 처리를 지원하지 않아 Ctrl+C로 끈다.
- **개발 MySQL + Kafka로 확인 (2026-11-19)**, 슬랙 대신 받은 글을 세는 로컬 웹훅:
  - 알림 20건, 릴레이 둘을 동시에 → 19 + 1로 나눠 넣음, 토픽 메시지 20개(중복 0)
  - 소비자 둘을 동시에 → 하나가 20건을 보냄, 받은 글 20개·서로 다른 글 20개
  - 오프셋을 0으로 되돌려 20건을 다시 읽게 함 → 20건 모두 "이미 보냄"으로 건너뜀, 더 간 글 0개
  - Kafka를 끄고 `--relay` → 10초 뒤 exit 1, 알림은 `published_at`이 빈 채로 남음 → Kafka를 켜고 `--relay` → 보냄
  - 소비자를 신호 처리 없이 죽인 뒤 다시 켜면 첫 메시지까지 45초 → 그룹에서 나가게 고친 뒤 1초
- **테스트**: 서버 142 → 150 (`tests/test_consumer.py` 7개, 마이그레이션 채우기 1개. 릴레이 테스트 2개는 가짜 큐로 바꿈). 진짜 Kafka는 테스트에서 띄우지 않는다. Kafka 구현체는 위 개발 환경 확인으로 본다.
