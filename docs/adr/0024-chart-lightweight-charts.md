# ADR-0024: 앱 차트는 TradingView Lightweight Charts를 WebView에 띄워 그린다

> (선택) English one-liner:

- 상태: 결정됨
- 날짜: 2026-11-20
- 관련: [plan.md](../plan.md) 12번 3단계, [docs/screens/stock.md](screens/stock.md) 4번·10번 "차트 라이브러리", [docs/design/ui-concept.md](design/ui-concept.md) 7-4 차트, [ADR-0023](0023-daily-candles-and-backfill.md) 차트 API, [ADR-0015](0015-realtime-readiness.md) 보충(닫힌 봉 + 열린 봉)
- 면접 노트: [notes/interview/signal-candles-storage.md](../../notes/interview/signal-candles-storage.md) Q9

## 맥락

3단계 종목 상세에 일봉 차트를 그린다. 4단계부터는 후지모토의 지표(RSI, MACD, 일목균형표)와 과거에 켜진 날을 같은 차트에 얹는다. 앱은 Flutter이고 아이폰·안드로이드만 만든다 (`app/`에 `android`·`ios`만 있다). 웹 차트는 첫 버전에 없다 (stock.md 8번).

차트가 할 일:

- 캔들, 거래량. 상승 `up`(빨강)·하락 `down`(파랑), 거래량 막대 `line` (ui-concept 7-4).
- 지표를 **패널을 나눠** 한 시간 축에 담기: 가격 + 일목 / 거래량 / RSI / MACD.
- 켜진 날을 봉 아래 `lamp` 점으로.
- 과거로 밀면 차트 API의 `before`로 200봉씩 더 받기 (ADR-0023 D).
- 나중에 실시간이 생기면 마지막(열린) 봉만 갱신하기 (ADR-0015 보충).

지표 값은 서버가 계산해 준다. 차트는 받은 숫자를 그리기만 한다 (stock.md 7번, 판정과 같은 숫자).

## 선택지

| | 방법 | 얻는 것 | 잃는 것 |
| --- | --- | --- | --- |
| A | **TradingView Lightweight Charts**(JavaScript, Apache 2.0)를 `webview_flutter`에 띄움 | 증권사·거래소 웹에서 쓰는 차트. Canvas로 보이는 영역만 그림. v5의 패널(pane)로 지표를 시간 축 하나에 나눠 담음. 마커·가격선·마지막 봉 갱신·보이는 구간 이벤트가 있음. 나중에 웹 차트도 같은 것을 씀 | WebView 하나와 Dart ↔ JS 다리 코드. JS 파일을 앱에 넣어야 함. 위젯 테스트로 차트 안쪽은 못 봄. TradingView 표기를 넣어야 함 |
| B | TradingView Advanced Charts (Charting Library) | 지표·드로잉 도구가 다 있음 | 신청·승인이 있어야 받을 수 있고, 공개 환경이어야 하며 개인용·유료 벽 뒤는 안 됨. 지표는 우리 서버가 계산하니 대부분 필요 없음. WebView는 A와 같음 |
| C | Flutter 패키지 (`candlesticks`, Syncfusion 등) | 앱 안에서 바로 그림. 다리 코드 없음. `flutter test`로 확인 쉬움 | 여러 패널을 시간 축 하나로 묶는 기능이 패키지마다 다르고 직접 맞춰야 하는 경우가 많음. 유지 상태가 들쭉날쭉. Syncfusion은 커뮤니티 라이선스 조건. 웹은 따로 |

## 결정

**A. Lightweight Charts를 WebView에 띄운다.** **사용자 결정 (2026-11-20)**: "Lightweight Charts로 할게요. 지표 패널을 나눠 담을 수 있으니까."

- 버전 `lightweight-charts@5.2.1`(2026-08-12). 5.3.0(2026-11-10)은 나온 지 열흘이라 쓰지 않는다. 버전을 올릴 때는 이 줄을 고친다.
- **JS 파일은 앱에 넣는다** (`app/assets/chart/`). CDN에서 받지 않는다. 오프라인에서도 차트가 뜨고, 앱이 외부 서버에 요청을 보내지 않는다. 라이선스(`LICENSE`)와 고지(`NOTICE`)를 같은 폴더에 둔다.
- **TradingView 표기**는 두 가지로 지킨다. 링크는 차트의 `attributionLogo`(기본 켜짐)를 끄지 않는 것으로, 고지(`NOTICE`) 문장은 설정 → 오픈소스 라이선스(`showLicensePage`, `LicenseRegistry`)에 넣는 것으로. 라이선스 README가 "사용자가 볼 수 있는 앱 화면에 NOTICE의 고지와 TradingView 링크를 넣으라"고 한다.
- **다리는 한 파일**(`lib/stock_chart.dart`, 2026-11-20부터 `lib/ui/stock/web_chart.dart`, ADR-0027)에만 둔다. Dart → JS는 `runJavaScript`로 봉 목록(JSON)을 넘기고, JS → Dart는 `JavaScriptChannel`로 "준비됨", "더 과거가 필요함"을 보낸다. 화면 코드는 이 위젯과 차트 API 클라이언트(`lib/chart_api.dart`)만 안다.
- 위젯 테스트에서는 WebView를 띄우지 않는다. 화면이 차트 위젯을 만드는 함수를 주입받아, 테스트는 넘긴 봉만 기록하는 가짜를 넣는다.
- 원화는 가격 축을 소수 없이, 달러는 소수 두 자리로 그린다(통화를 차트에 넘긴다). 패널 구분선은 `line` 색.
- 지금 그리는 것: 캔들(패널 0), 거래량(패널 1). 지표 패널(RSI, MACD)과 일목, 켜진 날 마커는 4단계 `method`에서 붙인다. 일목 구름(두 선 사이 칠하기)은 기본 기능에 없어 플러그인을 만든다.

## 이유

> 내 말로 다시 쓰기. "Flutter 앱인데 굳이 WebView에 JS 차트를 띄우는 이유"를 두 문장으로 여기 적는다.
>

## 트레이드오프

### 얻는 것

>

### 잃는 것

>

## 만든 것 (2026-11-20)

- `app/assets/chart/` (Lightweight Charts 5.2.1, `index.html`, `chart.js`, `LICENSE`, `NOTICE`), `lib/chart_api.dart`, `lib/stock_chart.dart`, `lib/stock_screens.dart`의 종목 상세(가격·전일 대비·기준일·기간 단추 3개월·1년·5년·차트, 처음 여는 종목에서 실패하면 [다시 시도], 덜 채운 종목 안내). 검색 자리에는 2단계 전까지 종목 코드로 여는 임시 칸.
- 과거로 밀면 JS가 `older`를 보내고 화면이 `before`로 다음 쪽을 받아 앞에 붙인다(보던 자리 유지). 1년·5년을 누르면 그만큼 받은 뒤 기간을 다시 맞춘다.
- 앱 테스트 16 → 26 (차트 자리는 가짜). JS 차트는 Mac Chrome 헤드리스로 같은 파일을 열어 캔들·거래량 패널·로고·원화 눈금·`ready` 신호를 확인했다. 실제 아이폰·안드로이드 기기 확인은 아직.

## 다시 볼 때

- **WebView가 느리거나 메모리를 많이 쓸 때.** 5년치(약 1,250봉)와 지표 패널 넷을 실제 기기에서 그려 보고, 끊기면 C를 다시 본다.
- **웹 차트를 만들 때.** 같은 `assets/chart/`의 JS를 웹(`web/`)에서도 쓸 수 있는지 본다.
- **Lightweight Charts 라이선스 조건이 바뀔 때.** `NOTICE`를 다시 읽는다.
