# ADR-0028: 내 수치는 매매법 수치와 회원 값을 한 테이블(member_settings, scope로 구분)에 바꾼 값만 저장한다

> (선택) English one-liner:

- 상태: 결정됨
- 날짜: 2026-11-20
- 관련: [plan.md](../plan.md) 12번 4단계, [server/docs/method-parameters.md](../server/docs/method-parameters.md) 41개 매매법 수치, [conventions](conventions.md) 12-2·12-3, [accounts-privacy.md](../accounts-privacy.md)
- 면접 노트: [notes/interview/signal-method-settings.md](../../notes/interview/signal-method-settings.md)

## 맥락

4단계는 회원이 바꾼 수치를 저장한다. 41개 매매법 독스트링을 읽어 보니(method-parameters.md) 수치는 매매법마다 이름과 개수가 다르고, 종류도 정수·실수·비율·선택지·켜기끄기로 다섯 가지다. 그 밖에 계좌 크기와 거래당 위험 %처럼 매매법과 상관없는 회원 값이 여러 매매법에서 쓰인다.

## 결정

- **범위 (사용자 결정, 2026-11-20)**: 매매법 수치 + 회원 값 두 개(계좌 크기, 거래당 위험 %). 종목별 값(내가 산 값·산 날)은 넣지 않는다. "계좌 크기랑 위험 %는 회원 값으로."
- **계좌 크기 (사용자 결정)**: 선택 항목이고 원화·달러를 따로 받는다. 비워 두면 수량 계산만 비우고 알림은 그대로다. 하나로 받으면 서버가 환율과 그 시점을 정해야 한다.
- **저장 (사용자 결정)**: 한 테이블에 scope로 나눈다. "저장이랑 확인을 한 벌로 쓸 수 있으니까."

  ```
  member_settings(member_id → members.id, scope, overrides JSON, alerts JSON, updated_at)
    기본키 (member_id, scope)
    scope = 매매법 키(fujimoto …) 또는 account(회원 값)
  ```

  | | 방법 | 얻는 것 | 잃는 것 |
  | --- | --- | --- | --- |
  | A | `members`에 칸 | SQL로 바로 읽힘 | 로그인 식별 테이블에 매매 정보가 섞이고 값이 늘 때마다 마이그레이션 |
  | B | 회원 값만 따로 테이블 | 회원 값이 깔끔히 모임 | 매매법 수치와 저장·확인·API가 두 벌 |
  | **C** | **같은 테이블, scope** | 저장·확인·API·화면이 한 벌. 값이 늘어도 선언만 더함 | scope에 매매법과 account가 섞임. JSON이라 SQL 조회가 어려움(할 일이 없음) |

- **기본값은 코드에 두고, 바꾼 값만 저장한다 (사용자 결정 2026-11-20, "바꾼 값만 저장하고 기본값은 코드에 두자").** 마스터 테이블에 기본값을 두는 안도 봤다. 배포 없이 기본값을 바꿀 수 있지만 코드(판정)와 DB가 어긋날 수 있고 원본이 독스트링·코드·DB 세 곳으로 나뉜다. 기본값은 원전 값이라 거의 안 바뀌고, 바뀔 때는 판정 코드도 같이 바뀌는 경우가 많다. SQL로 보거나 관리 화면이 필요해지면 "코드가 원본, 테이블은 거울"을 더한다. 앱은 `GET /v1/methods`로 기본값을 받아 칸을 채우고, 사용자가 바꾼 값만 `PUT`으로 보낸다. 바꾼 값만이라 기본값을 고치면 안 바꾼 칸은 따라가고, 바꾼 칸은 그대로다 (`overrides`). 기본값은 코드 선언이 들고 있어, 기본값을 고치면 안 바꾼 사람은 저절로 따라간다 (plan.md 8번). 칸 이름을 `values`로 하지 않은 것은 MySQL 예약어라서다.
- **scope에 들어갈 수 있는 값은 코드에 선언된 것뿐**이고 서비스가 확인한다(매매법 목록 + `account`). DB CHECK로 두면 매매법을 더할 때마다 마이그레이션이 생긴다.
- **외래키 (사용자 요청)**: `member_settings.member_id → members.id`. 종목 외래키(`stocks.id`)는 이 테이블에 종목 칸이 없어 해당하지 않고, 5단계 즐겨찾기에서 건다. 탈퇴는 cascade에 맡기지 않고 `erase()`가 설정을 **회원보다 먼저** 지운다(conventions 12-2). 순서를 뒤집으면 MySQL이 `1451`로 막는 것을 확인했다.
- 계좌 크기는 금융 정보라 열람 화면에 보이고 탈퇴하면 지운다. 처리방침 수집 항목에 "계좌 크기(선택, 수량 계산)"를 더한다.

## 수치 선언과 확인 (2026-11-20, 사용자 동의: "그 모양으로 후지모토부터")

- **한 수치만 보고 확인할 것은 `Parameter`에** 적는다: 종류(`Kind`: 정수·실수·비율·선택지·켜기끄기), 단위, 최소·최대, 선택지 목록. 비율은 `0.08` = 8%로 저장하고 화면에서만 %로 보인다(API 계약 conventions 7번 "1 = 100%").
- **두 수치를 같이 봐야 하는 것은 매매법의 `rules`에** 적는다: `LessThan("macd_fast", "macd_slow")` 같은 관계 규칙.
- **확인은 `domain/checking/settings.py`의 `check_overrides` 하나**가 한다: ① 모르는 키 거절 ② 수치마다 종류·범위 ③ 기본값 위에 바꾼 값을 덮은 **최종 수치**로 관계 규칙. 바꾼 값만 저장하므로, 빠른 선 하나만 바꿔도 느린 선 기본값과 비교해야 한다. 값 하나가 틀렸으면 관계는 보지 않는다.
- 후지모토부터 선언했다. 최대값은 매일 검사가 읽는 일봉 200개 안에서 계산이 끝나게 잡았다(MACD 느린 선 + 시그널, 일목 선행스팬 B + 기준선). 나머지 40개는 판정 규칙을 만들 때 method-parameters.md를 보고 선언한다.

## 이유

> 내 말로 다시 쓰기.
>

## 만든 것 (2026-11-20)

- `Kind`, `Parameter`(종류·단위·최대·선택지), `LessThan`, `System.rules`, `domain/checking/settings.py`(`check_overrides`, `Problem`). 후지모토 선언·관계 규칙 4개·독스트링 수치 줄. 테스트 `tests/test_settings_check.py` 5개: 범위·종류·모르는 키, 기본값과의 관계, 비율·선택지·켜기끄기.

- 테이블 `member_settings`(마이그레이션 `ac94fecad70e`), `erase()`가 설정을 먼저 지움. 테스트 `tests/test_member_settings.py`(SQLite·MySQL): 탈퇴한 회원의 설정만 지워지고 JSON이 모양 그대로 돌아옴. MySQL에서 없는 회원으로 넣으면 `1452`, 지우는 순서를 뒤집으면 `1451`.
- 서버 API (`b11cbfb`): `GET /v1/methods`, `GET·PUT /v1/me/settings/{scope}`, 회원 값 `account`, 422 `problems`.
- 앱: 매매법 탭(`/methods`, 로그인 없이 대표 매매법·기본 수치·조건)과 내 수치(`/methods/:scope`, 로그인 필요, `loginRequiredBelow`). 선언으로 칸을 그린다: 정수·실수는 숫자 칸과 단위, 비율은 %로 넣고 소수로 보냄, 선택지는 드롭다운, 켜기·끄기는 스위치. 칸 아래에 기본값을 보이고, 서버 거절 문장을 그 칸 아래에. 알림 조건은 매수·매도로 나눈 체크, 모두 켜면 null(모든 조건). 앱 테스트 42 → 49.
