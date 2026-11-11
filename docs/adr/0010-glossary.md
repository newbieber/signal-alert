# ADR-0010: 용어 통일 — 한국어 한 개념에 영어 이름 하나, 매매법은 method

> (선택) English one-liner:

- 상태: 결정됨
- 날짜: 2026-11-10
- 관련: [docs/conventions.md](../conventions.md) 8번 용어집 (원본), [ADR-0002](0002-server-architecture.md) 서버 구조, [plan.md](../../plan.md) 9번

## 맥락

같은 것을 부르는 이름이 이미 갈라져 있었다 (2026-11-10).

- **매매법**: 기획과 API 초안은 `method`(`GET /v1/methods`, `?method=`), 서버 코드는 `System` 클래스(`domain/checking/system.py`, `ready_systems()`).
- **켜짐**: 화면은 "켜짐", 코드는 `fired`·`newly_fired`.
- **내 종목**: 기획은 "즐겨찾기", 화면은 "담기", API 초안은 `watchlist`.

2단계부터 앱·웹·서버가 같은 개념을 동시에 다룬다. 이름이 갈라지면 API 필드, DB 컬럼, 화면 코드에서 같은 것을 다른 이름으로 찾게 된다. 이렇게 맞춘 공용 어휘를 흔히 유비쿼터스 언어(Ubiquitous Language)라고 부른다.

## 선택지

### 매매법의 영어 이름

| | 이름 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| A | `system` (서버 코드에 맞춤) | 서버 코드 그대로 | "trading system"은 통하지만 화면·기획의 "매매법"과 멀고, API 초안을 고쳐야 함 |
| B | **`method` (기획·API에 맞춤), Python 클래스만 `TradingMethod`** | 화면·API·DB가 같은 단어. 클래스 이름이 언어의 method(메서드)와 헷갈리지 않음 | 서버 클래스·함수 이름을 바꿔야 함 |

### 언제 바꿀까

| | 시점 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| C | 지금 한꺼번에 | 바로 맞춰짐 | 기능과 상관없는 큰 변경. 2단계는 매매법을 건드리지 않음 |
| D | **4단계(매매법 수치 저장) 시작 때** | 매매법 코드를 어차피 고칠 때 같이 바꿈 | 그때까지 `System`과 `method`가 같이 있음 |

## 결정

B와 D.

- 용어집은 [conventions.md 8번](../conventions.md#8-용어집)이 원본이다. 새 용어는 코드에 쓰기 전에 거기 먼저 넣는다.
- 매매법: API·DB·앱·웹은 `method`. 서버 Python 클래스는 `TradingMethod`. 바꿀 때 봉 단위 `interval`을 같이 둔다 ([ADR-0015](0015-realtime-readiness.md)). 지금의 `System`, `ready_systems()`, `system.py`는 4단계를 시작할 때 이름을 바꾸고, 그 커밋은 이름 변경만 담는다.
- 켜짐은 `fired`, 처음 켜짐은 `newly_fired` 그대로 쓴다. 화면 문구만 "켜짐"이다.
- 내 종목·즐겨찾기·담기는 코드에서 모두 `watchlist`(`add`, `remove`)다. 화면 문구는 "담기"로 맞춘다.

## 이유

> 내 말로 다시 쓰기. "이름 하나를 맞추는 데 ADR까지 쓰는 이유"를 두 문장으로 여기 적는다.
>

## 트레이드오프

### 얻는 것

>

### 잃는 것

>

## 다시 볼 때

- 4단계 시작 때 `System` → `TradingMethod` 이름 변경을 했는지.
- 후지모토 외 매매법이 생겨 "단계(stage)", "비율" 같은 새 용어가 나올 때.
