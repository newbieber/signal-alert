/// 앱의 지금 버전. 서버에 업데이트가 필요한지 물을 때 보낸다 (ADR-0036).
///
/// `pubspec.yaml`의 `version`에서 빌드 번호(+ 뒤)를 뺀 값과 같아야 한다. 둘이 어긋나면 `test/update_test.dart`가 실패한다.
/// 버전을 올릴 때 두 곳을 같이 고친다.
const appVersion = '1.0.0';
