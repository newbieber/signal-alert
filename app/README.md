# signal 앱

아이폰과 안드로이드에서 쓰는 앱이다. 앱을 열면 로그인하지 않아도 홈이 보이고, 검색·종목 상세·매매법 설명·설정은 로그인 없이 들어간다. 담기·적용·내 수치 저장·알림·내 정보는 로그인한 뒤에 쓴다 ([ADR-0026](../docs/adr/0026-browse-without-login.md)). 로그인 화면에는 비밀번호 칸이 없고, 로그인 버튼 순서는 기기 지역을 따른다.

앱에는 아직 구글 로그인을 연결하지 않았다. 웹은 서버의 구글 로그인을 쓰며, 방법은 [../web/README.md](../web/README.md)에 있다.

명령은 Windows PowerShell과 Mac이 같다. `app` 폴더에서 실행한다. 아이폰 빌드는 Mac에서만 된다.

```
flutter pub get
flutter run
```

연결된 기기가 여러 개면 하나를 고른다. 안드로이드는 `-d android`, 아이폰 시뮬레이터는 `-d ios`다. `ios`는 Mac에서만 쓸 수 있다.

## 지원 범위

안드로이드 8.0(API 26) 이상, iOS 15.0 이상, 화면 폭 320 이상의 휴대폰 세로 화면이다 ([ADR-0035](../docs/adr/0035-support-range.md)).

## 버전과 업데이트 안내

앱은 켜질 때 서버에 업데이트가 필요한지 묻는다 ([ADR-0036](../docs/adr/0036-app-update-policy.md)). 서버가 느리거나 실패하면 그대로 켜진다.

버전을 올릴 때는 `pubspec.yaml`의 `version`과 `lib/app/version.dart`의 `appVersion`을 같이 고친다. 어긋나면 `test/update_test.dart`가 실패한다.

## 개발용 입구 (첫 실행 안내 다시 보기)

앱을 열면 로그인하지 않아도 하단 탭 세 개와 홈·검색·종목 상세가 보인다 ([ADR-0026](../docs/adr/0026-browse-without-login.md)). 앱에 구글 로그인이 아직 없어서, 가입 직후 화면(첫 실행 안내)과 로그인한 상태의 홈은 개발용 입구로 본다. 아래 값을 넣고 실행할 때만 로그인 화면(홈이나 설정의 [로그인])에 "로그인 없이 틀 보기 (개발용)"가 나오고, 일반 빌드에는 보이지 않는다. 명령은 공통이다.

```
flutter run --dart-define=SIGNAL_DEV_SHELL=true
```

서버 주소가 로컬(`http://127.0.0.1:8010`)이 아니면 `--dart-define=SIGNAL_SERVER_URL=주소`를 같이 넣는다. 안드로이드 에뮬레이터에서 내 컴퓨터의 서버를 부를 때는 `http://10.0.2.2:8010`이다.

미리보기에는 토큰이 없어서 설정 → 내 정보에 "로그인이 필요합니다"가 나온다. 설정 → 미리보기 나가기를 누르면 로그인하지 않은 둘러보기 상태로 돌아간다.

## 화면과 라우트 주소

화면 이동은 go_router다 (고른 이유: [ADR-0003](../docs/adr/0003-app-navigation.md)). 라우트 주소 표와 들어가는 규칙은 `lib/app/router.dart` 맨 위에 있다. 화면 기획은 [docs/screens/](../docs/screens/home.md)에 있다.

`lib/`는 서버처럼 계층과 포트·어댑터로 나눈다 ([ADR-0027](../docs/adr/0027-app-layers-ports-adapters.md)). 의존 방향은 `ui → services → ports → domain`, `adapters → ports·domain`이고, 구현체를 고르는 곳은 `app/app.dart` 하나다. 규칙은 `test/architecture_test.dart`가 허용 목록으로 지킨다.

| 폴더 | 맡는 일 | 파일 |
| --- | --- | --- |
| `main.dart` | 앱 시작 | |
| `app/` | 조립 지점: 구현체를 골라 서비스를 만들고 라우터에 넘긴다. 라우트 주소 표와 들어가는 규칙(`entryFor`, 로그인이 필요한 경로) | `app.dart`, `router.dart`, `licenses.dart` |
| `domain/` | 순수 Dart 모델과 규칙. Flutter·http를 모른다 | `account.dart`, `market.dart`(일봉·기간·거래일 변환), `stock.dart`, `method_settings.dart`(수치 선언·내 설정), `login_providers.dart` |
| `ports/` | 서비스가 바깥에 바라는 인터페이스 | `account_gateway.dart`, `chart_source.dart`, `stock_search.dart`, `recent_stock_store.dart`, `device_id_store.dart`, `settings_gateway.dart` |
| `services/` | 유스케이스와 로그인 상태 | `account_service.dart`, `chart_service.dart`, `search_service.dart`, `settings_service.dart`(바꾼 값만 보냄), `session.dart` |
| `adapters/http/` | 서버 API 클라이언트. snake_case와 거래일 문자열은 여기서만 바꾼다 | `account_api.dart`, `chart_api.dart`, `search_api.dart`, `settings_api.dart` |
| `adapters/storage/` | 기기 저장소. 서버로 보내지 않는다 | `device_id.dart`(조회 수 중복 거르기, ADR-0025), `recent_stocks.dart`(최근 본 종목 10개) |
| `ui/common/` | 하단 탭, 고지, 색 토큰, 테마, 여러 화면이 쓰는 부품, 가격 표기 | `shell.dart`, `notice.dart`, `colors.dart`, `theme.dart`, `parts.dart`, `format.dart`, `mark.dart`(아이콘 그림과 불러오는 중 표시) |
| `ui/splash/` | 앱을 켤 때 네이티브 시작 화면에서 이어받는 스플래시 (ADR-0032) | `splash_gate.dart` |
| `ui/home/` | 홈 탭: 검색창, 최근 본 종목(마지막 종가와 작은 선) | `home_screen.dart` |
| `ui/watch/` | 관심 탭. 종목 담기를 만들 때 채운다 (ADR-0031) | `watch_screen.dart` |
| `ui/stock/` | 검색(0.3초 디바운스, 늦은 응답 버리기, 최근 본 종목), 종목 상세(가격·기간 단추·차트), 차트 계약과 WebView 구현(ADR-0024) | `search_screen.dart`, `stock_screen.dart`, `chart_view.dart`, `web_chart.dart` |
| `ui/methods/` | 매매법 탭(대표 매매법과 기본 수치, 로그인 없이), 내 수치(`/methods/:scope`, 로그인 필요: 선언으로 칸을 그리고 바꾼 값만 저장, 서버 거절 문장을 칸 아래에) | `methods_screen.dart`, `setting_screen.dart`, `stepper_field.dart`(− 30 +), `parameter_text.dart`(비율 %·단위 표기, 지표별 묶음, 조건 문장) |
| `ui/settings/` | 내 정보 탭, 계정 관리, 처리방침 | `settings_screen.dart`, `account_home.dart`, `privacy_policy.dart` |
| `ui/auth/` | 로그인·가입, 첫 실행 안내 | `auth_screen.dart`, `intro_screen.dart` |
| `assets/chart/` | Lightweight Charts 5.2.1 JS, 다리(`index.html`·`chart.js`), `LICENSE`·`NOTICE` | |

서버로 시각을 보내거나 받는 기능을 만들 때는 [컨벤션 7-1](../docs/conventions.md#7-1-시각-주고받기-앱웹--서버)을 따른다. 순간은 `toUtc().toIso8601String()`으로 보내고, 화면에 보일 때만 `toLocal()`한다.

테스트는 공통으로 `flutter test`다. 커밋 전에는 `dart format lib test`, `flutter analyze`, `flutter test`를 돌린다 ([컨벤션 11번](../docs/conventions.md#11-커밋-전-확인)).

## 종목 상세와 차트 (3단계)

차트는 TradingView Lightweight Charts를 WebView에 띄워 그린다 ([ADR-0024](../docs/adr/0024-chart-lightweight-charts.md)). JS 파일은 앱 안(`assets/chart/`)에 넣어 두어 오프라인에서도 뜨고 CDN을 부르지 않는다. 데이터는 서버 차트 API에서 200봉씩 받고, 차트를 과거 끝까지 밀거나 1년·5년을 누르면 그만큼 과거를 더 받는다. 서버는 저장한 일봉만 읽으므로 이때 토스를 부르지 않는다.

서버를 켜 두고(`server`에서 `uv run signal`) 앱을 연 뒤(로그인하지 않아도 된다), 홈의 검색창에 이름이나 코드(예: `삼성`, `005930`, `soxl`)를 쳐서 결과를 누른다. 서버 `stocks`가 비어 있으면 결과가 없으니 `--sync-stocks`를 먼저 돌린다. 명령은 공통이다.

```
flutter run --dart-define=SIGNAL_DEV_SHELL=true
```

TradingView 표기는 차트 왼쪽 아래 로고(`attributionLogo`)와 설정 → 오픈소스 라이선스의 고지로 지킨다. 끄지 않는다.

위젯 테스트는 WebView를 띄우지 못해서 차트 자리에 가짜를 넣는다. JS 차트가 실제로 그려지는지는 기기에서 보거나, Chrome 헤드리스로 `assets/chart/`를 열어 본다 (2026-11-20 Mac에서 캔들·거래량 패널·로고·원화 눈금 확인).
