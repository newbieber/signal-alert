# signal 앱

아이폰과 안드로이드에서 쓰는 앱이다. 첫 화면은 로그인·회원가입이고 비밀번호 칸은 없으며, 로그인 버튼 순서는 기기 지역을 따른다.

앱에는 아직 구글 로그인을 연결하지 않았다. 웹은 서버의 구글 로그인을 쓰며, 방법은 [../web/README.md](../web/README.md)에 있다.

명령은 Windows PowerShell과 Mac이 같다. `app` 폴더에서 실행한다. 아이폰 빌드는 Mac에서만 된다.

```
flutter pub get
flutter run
```

연결된 기기가 여러 개면 하나를 고른다. 안드로이드는 `-d android`, 아이폰 시뮬레이터는 `-d ios`다. `ios`는 Mac에서만 쓸 수 있다.

## 로그인 없이 탭 틀 보기 (개발용)

앱에 구글 로그인이 아직 없어서, 로그인 뒤 화면(하단 탭 세 개)은 개발용 입구로 들어가 본다. 아래 값을 넣고 실행할 때만 로그인 화면에 "로그인 없이 틀 보기 (개발용)"가 나오고, 일반 빌드에는 보이지 않는다. 명령은 공통이다.

```
flutter run --dart-define=SIGNAL_DEV_SHELL=true
```

미리보기에는 토큰이 없어서 설정 → 내 정보에 "로그인이 필요합니다"가 나온다. 설정 → 미리보기 나가기를 누르면 로그인 화면으로 돌아간다.

## 화면과 라우트 주소

화면 이동은 go_router다 (고른 이유: [ADR-0003](../docs/adr/0003-app-navigation.md)). 라우트 주소 표와 들어가는 규칙은 `lib/router.dart` 맨 위에 있다. 화면 기획은 [docs/screens/](../docs/screens/home.md)에 있다.

| 파일 | 맡는 일 |
| --- | --- |
| `main.dart` | 앱 시작, 라우터를 한 번 만든다 |
| `router.dart` | 라우트 주소 표, 로그인·첫 실행 안내 검사(`entryFor`) |
| `session.dart` | 로그인 상태. 라우터가 듣는다 |
| `shell.dart` | 하단 탭 세 개 |
| `home_screen.dart` | 내 종목 탭 첫 화면: 검색창, 내 종목, 시장 순위 |
| `stock_screens.dart` | 검색, 종목 상세 (2·3단계에서 채움) |
| `methods_screen.dart` | 매매법 탭 (4단계에서 채움) |
| `settings_screen.dart` | 설정 탭 |
| `intro_screen.dart` | 첫 실행 안내 세 장 |
| `auth_screen.dart`, `account_home.dart`, `privacy_policy.dart` | 로그인·가입, 내 정보, 처리방침 |

서버로 시각을 보내거나 받는 기능을 만들 때는 [컨벤션 7-1](../docs/conventions.md#7-1-시각-주고받기-앱웹--서버)을 따른다. 순간은 `toUtc().toIso8601String()`으로 보내고, 화면에 보일 때만 `toLocal()`한다.

테스트는 공통으로 `flutter test`다. 커밋 전에는 `dart format lib test`, `flutter analyze`, `flutter test`를 돌린다 ([컨벤션 11번](../docs/conventions.md#11-커밋-전-확인)).

이 프로젝트는 (../server)와 통신하여 사용자가 등록한 종목(코드)와 정의한 매수 시그널을 푸시 알림을 보내주는 기능과 차트기능을 제공한다.
/ios 디렉토리는 아이폰을 대상으로 개발을 진행
/android 디렉토리는 안드로이드 휴대폰을 대상으로 개발을 진행
