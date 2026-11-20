# ADR-0027: 앱 lib/도 서버처럼 계층(ui → services → ports → domain)과 포트·어댑터로 나눈다

> (선택) English one-liner:

- 상태: 결정됨
- 날짜: 2026-11-20
- 관련: [ADR-0002](0002-server-architecture.md) 서버 계층형, [ADR-0020](0020-adapters-and-ports.md) 서버 adapters·ports, [ADR-0003](0003-app-navigation.md) 앱 화면 이동, [ADR-0024](0024-chart-lightweight-charts.md) 차트, [app/README.md](../app/README.md)

## 맥락

2026-11-20 앱 `lib/`에는 파일 20개(약 2,200줄)가 한 층에 섞여 있었다.

- **도메인 모델이 HTTP 클라이언트 파일 안에 있었다.** `Member`·`Session`은 `account_api.dart`에, `ChartCandle`·`ChartPage`는 `chart_api.dart`에, `FoundStock`은 `search_api.dart`에 있었다. 화면이 모델을 쓰려면 HTTP 파일을 import해야 했다.
- **화면이 구현체를 직접 알았다.** `StockScreen`은 `ChartApi()`를, `AuthScreen`은 `AccountApi()`를 기본값으로 만들었다. 테스트는 `MockClient`로 HTTP를 흉내 내야 했다.
- **한 파일이 너무 많은 일을 했다.** `stock_screens.dart` 445줄에 검색, 종목 상세, 가격 표기, 색 토큰이 같이 있었다.

서버는 계층형 + 포트·어댑터로 정리되어 있다 (ADR-0002, 0020). 사용자가 앱도 같은 원칙으로 나누자고 했다: "레이어드 아키텍처와 헥사고날 사용할 거 같은데."

## 선택지

### 큰 틀

| | 방법 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| A | **계층 먼저**: `lib/domain`, `ports`, `services`, `adapters`, `ui`, `app` | 서버와 같은 모양이라 두 프로젝트를 같은 규칙으로 읽음. import 규칙 테스트를 폴더 이름으로 간단히 씀 | 기능 하나(예: 검색)를 고치면 여러 폴더를 오감 |
| B | 기능 먼저: `lib/stock/{domain,ports,adapters,ui}`, `lib/account/...` (Flutter에서 흔한 feature-first) | 기능 하나가 한 폴더에 모임 | 서버와 모양이 달라짐. 여러 기능이 같이 쓰는 것(세션, 공통 위젯)의 자리를 따로 정해야 함 |

### 서비스(유스케이스) 층

| | 방법 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| 가 | 지금은 두지 않음 (화면 → 포트) | 지금 앱은 규칙이 거의 없어 한 줄짜리 전달 함수가 안 생김 | 규칙이 생길 때마다 화면에서 떼어 내야 함 |
| 나 | **처음부터 둠** (화면 → 서비스 → 포트) | 서버와 완전히 같은 계층. 화면에서 규칙을 떼어 낼 자리가 처음부터 있음 | 지금은 대부분 포트에 넘기기만 하는 함수 |

## 결정

**A와 나.** **사용자 결정 (2026-11-20)**: 큰 틀은 "A. 계층 먼저", 서비스 층은 "처음부터 둠".

```
lib/
  main.dart     앱 시작 (라이선스 등록, SignalApp 실행)
  app/          조립 지점: SignalApp(구현체 고르기), router(entryFor), licenses
  domain/       순수 Dart: account(Member·Session), market(ChartCandle·ChartPage·ChartPeriod·거래일 변환), stock(FoundStock),
                login_providers(지역별 로그인 버튼 순서), 각 실패 예외
  ports/        인터페이스: AccountGateway, ChartSource, StockSearch, RecentStockStore, DeviceIdStore
  services/     유스케이스: AccountService, ChartService(처음 쪽·과거 쪽·기간만큼 채우기), SearchService(검색·최근 본 종목),
                session(로그인 상태, ChangeNotifier)
  adapters/
    http/       account_api, chart_api, search_api (포트 구현, snake_case는 여기서만 바꿈)
    storage/    device_id, recent_stocks (shared_preferences)
  ui/
    common/     shell, notice(고지·NotYet·NeedsLogin), colors(색 토큰), format(가격 표기)
    home/ stock/(search_screen, stock_screen, chart_view, web_chart) methods/ settings/ auth/
```

- **의존 방향**: `ui → services → ports → domain`, `adapters → ports·domain`. `domain`은 아무것도 모른다.
- **구현체를 고르는 곳은 `app/app.dart` 하나다.** 서버의 `create_app`·`cli` 자리와 같다. 화면은 서비스를 생성자로 받고, 기본값으로 구현체를 만들지 않는다. 테스트는 서비스(또는 그 안의 포트)를 가짜로 넘긴다.
- **허용 목록 테스트** (`test/architecture_test.dart`): 계층마다 import해도 되는 것을 적고, 그 밖이면 실패한다. 금지 목록이 아니라 허용 목록이라 새 패키지·새 폴더가 생겨도 규칙에 없으면 실패한다 (서버 ADR-0020과 같은 이유). `lib/` 바로 아래에는 `main.dart`와 계층 폴더만 둔다.
- **두 곳은 따로 판단했다.**
  - `SessionStore`(로그인 상태)는 화면들이 읽는 앱 상태라 `app/`에 두면 `ui → app`으로 거꾸로 간다. 그래서 `services/session.dart`에 두고, 서비스 층에는 `flutter/foundation.dart`(ChangeNotifier)만 허용한다.
  - WebView 차트(`web_chart.dart`)는 바깥 시스템을 부르는 어댑터가 아니라 화면을 그리는 위젯이라 `ui/stock/`에 둔다. `webview_flutter`는 ui에서만 허용한다.
- 디바운스와 늦게 온 응답 버리기는 타이머·화면 상태라 검색 화면에 둔다. 검색어 다듬기와 최근 본 종목은 `SearchService`가 한다.

## 이유

> 내 말로 다시 쓰기. "화면이 HTTP 클라이언트를 직접 모르게 했을 때 얻는 것"을 두 문장으로 여기 적는다.
>

## 트레이드오프

### 얻는 것

>

### 잃는 것

>

## 만든 것 (2026-11-20)

- 파일 20개를 위 구조로 옮겼다 (`git mv`로 기록 유지). 도메인 모델과 예외(`AccountException`, `ChartException`, `SearchException`)를 HTTP 파일에서 떼어 냈다. `stock_screens.dart`는 `search_screen`·`stock_screen`·`colors`·`format`으로, `stock_chart.dart`는 `chart_view`(화면과 차트 사이 계약)와 `web_chart`(WebView 구현)로 나눴다.
- 기간 단추의 "그만큼 과거 채우기"를 화면에서 `ChartService.fillTo`로 옮겼다.
- 앱 테스트 36 → 42 (구조 규칙 6개). 기존 36개는 고치지 않고 생성자만 서비스로 바꿨다. 규칙 테스트는 화면에 어댑터 import를 일부러 넣으면 실패하는 것을 확인했다.

## 다시 볼 때

- **서비스가 계속 전달만 할 때.** 4단계(수치 저장 검증), 5단계(즐겨찾기 한도·상장 폐지 막기) 뒤에도 서비스가 포트를 넘기기만 하면 그 서비스만 걷어 낼지 본다.
- **화면 상태가 커질 때.** 지금은 `StatefulWidget`과 `ChangeNotifier`(세션)로 충분하다. 화면 사이에 나누는 상태가 늘면 상태 관리 패키지(Riverpod 등)를 새 ADR로 본다.
