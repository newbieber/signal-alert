# ADR-0009: API 계약 — JSON은 snake_case, 시각은 UTC ISO 8601, 거래일은 날짜만, 종목 코드는 문자열

> (선택) English one-liner:

- 상태: 결정됨
- 날짜: 2026-11-10
- 관련: [docs/conventions.md](../conventions.md) 7번 (원본 표), [ADR-0008](0008-conventions.md), [plan.md](../../plan.md) 9번 데이터와 API

## 맥락

서버는 Python(`snake_case`), 앱은 Dart(`camelCase`), 웹은 TypeScript(`camelCase`)다. 세 프로젝트가 만나는 지점은 HTTP JSON 하나뿐이라, 여기만큼은 규칙이 하나여야 한다. 2단계부터 검색·종목 상세·차트·순위 API가 줄지어 생긴다.

지금 코드 (2026-11-10):

- 서버 응답은 이미 `snake_case`다 (`processing_suspended`, `age_affirmed_at`). 시각은 `datetime.now(timezone.utc)`로 만들어 ISO 8601로 나간다. 오류는 FastAPI 기본 형식인 `{"detail": "..."}`다.
- 앱은 `account_api.dart`에서 `body['processing_suspended']`를 읽어 `Member.processingSuspended`로 바꾼다.
- 웹은 `accountApi.ts`의 `Member` 타입이 `snake_case` 그대로다.
- 일봉은 거래일이 시장마다 다르다. 같은 순간이라도 한국 장의 날짜와 뉴욕 장의 날짜가 다를 수 있다 (`Candle.session_date(market)`).

## 선택지

### JSON 필드 이름

| | 방법 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| A | **`snake_case`, 앱·웹이 클라이언트 파일 한 곳에서 바꿈** | 서버(Pydantic) 모델 이름과 JSON이 같음. 지금 API와 같아 바꿀 게 없음 | 앱·웹에 변환 코드가 필요함 |
| B | `camelCase`, 서버가 별칭(alias)으로 바꿈 | 앱·웹은 그대로 씀 | 서버 모델마다 별칭 설정. 지금 API와 앱·웹 코드를 모두 고침 |

### 시각과 날짜

| | 방법 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| C | 모든 것을 타임스탬프로 | 형식 하나 | "11월 9일 장"을 타임존으로 다시 계산해야 하고, 한국·미국에서 날짜가 하루 어긋나는 실수가 생김 |
| D | **순간은 UTC ISO 8601, 거래일은 `YYYY-MM-DD`(그 시장 현지 날짜)** | 알림·차트가 말하는 "그날"이 계산 없이 그대로 | 형식이 둘이라 필드 이름으로 구분해야 함 (`_at` = 순간, `session_date` = 거래일) |

## 결정

A와 D. 표 전체는 [conventions.md 7번](../conventions.md#7-api-계약)이 원본이다. 요점:

- JSON 필드와 쿼리 이름은 `snake_case`. 앱·웹은 API 클라이언트 파일(`account_api.dart`, `accountApi.ts` 같은 곳) 한 곳에서 언어 관례로 바꾸고, 화면 코드는 바뀐 이름만 쓴다. 웹의 기존 `Member` 타입은 웹이 로그인·개인정보 화면만 유지하는 동안(plan 6번) 그대로 두고, 그 파일을 고칠 때 맞춘다.
- 순간(`..._at`)은 타임존을 포함한 ISO 8601로 쓰고, 서버는 UTC로 저장·응답한다. 화면에 보여 줄 때 기기 시간대로 바꾼다.
- 거래일(`session_date`)은 `YYYY-MM-DD`, 그 시장의 현지 날짜다.
- 종목 코드는 항상 문자열이다. `005930`을 숫자로 바꾸면 `5930`이 된다.
- 가격은 JSON 숫자로 주고 옆에 `currency`를 둔다. 비율은 소수로 준다(1 = 100%).
- 엔드포인트 경로는 `/v1/` + 복수 명사, 여러 단어는 kebab-case.
- 오류는 상태 코드 + `{"detail": "한국어 문장"}`. 앱·웹이 이유별로 다르게 처리해야 하는 오류가 생기면 그때 `code`를 더한다.
- 다른 사람의 리소스는 403이 아니라 404로 응답한다 (home.md 6-2).

## 이유

> 내 말로 다시 쓰기. "거래일을 타임스탬프가 아니라 날짜 문자열로 주는 이유"를 두 문장으로 여기 적는다.
>

## 트레이드오프

### 얻는 것

>

### 잃는 것

>

## 다시 볼 때

- 가격 계산을 앱에서 하게 될 때. 지금은 서버가 계산하고 앱은 그리기만 한다 (stock.md 7번). 앱이 금액을 더하고 빼기 시작하면 실수(float) 오차 때문에 문자열 소수나 정수(원·센트 단위)를 다시 본다.
- 오류 `code`가 필요해질 때 (예: 종목 한도 422를 다른 422와 구분).
- API 문서를 자동으로 만들 때. FastAPI의 OpenAPI 스키마에서 앱·웹 타입을 생성하면 손으로 바꾸는 코드가 줄어든다.
