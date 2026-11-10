import 'package:flutter/foundation.dart';
import 'package:signal_app/account_api.dart';

/// 로그인 상태. 라우터가 이 값을 듣고(refreshListenable) 로그인 화면, 첫 실행 안내, 탭 틀 사이를 오간다.
///
/// 미리보기는 개발용 입구(`--dart-define=SIGNAL_DEV_SHELL=true`)로 들어온 상태다. 토큰이 없어서
/// 서버를 부르는 화면은 "로그인이 필요합니다"를 보인다.
class SessionStore extends ChangeNotifier {
  String _token = '';
  Member? _member;
  bool _preview = false;
  bool _needsIntro = false;

  String get token => _token;
  Member? get member => _member;
  bool get preview => _preview;
  bool get needsIntro => _needsIntro;
  bool get signedIn => _preview || (_token.isNotEmpty && _member != null);

  /// 가입 직후면 [firstTime]을 켠다. 첫 실행 안내를 한 번 보인다 (docs/screens/home.md 5번).
  void signIn(String token, Member member, {required bool firstTime}) {
    _token = token;
    _member = member;
    _preview = false;
    _needsIntro = firstTime;
    notifyListeners();
  }

  /// 미리보기에서도 첫 실행 안내를 볼 수 있게 한 번 보인다.
  void enterPreview() {
    _token = '';
    _member = null;
    _preview = true;
    _needsIntro = true;
    notifyListeners();
  }

  void updateMember(Member member) {
    _member = member;
    notifyListeners();
  }

  void finishIntro() {
    _needsIntro = false;
    notifyListeners();
  }

  void signOut() {
    _token = '';
    _member = null;
    _preview = false;
    _needsIntro = false;
    notifyListeners();
  }
}
