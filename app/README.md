# signal 앱

아이폰과 안드로이드에서 뜨는 앱이다. 첫 화면은 로그인과 회원가입이다. 비밀번호 칸은 없다. 버튼 순서는 기기 지역을 따른다.

구글 로그인 연결은 아직 없다. 웹은 서버의 구글 로그인을 쓴다. 방법은 [../web/README.md](../web/README.md)에 있다.

명령은 Windows PowerShell과 Mac이 같다. `app` 폴더에서 실행한다. 아이폰 빌드는 Mac에서만 된다.

```
flutter pub get
flutter run
```

연결된 기기가 여러 개면 하나를 고른다. 안드로이드는 `-d android`, 아이폰 시뮬레이터는 `-d ios`다. `ios`는 Mac에서만 있다.
