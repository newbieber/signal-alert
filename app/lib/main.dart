import 'package:flutter/widgets.dart';
import 'package:signal_app/app/app.dart';
import 'package:signal_app/app/licenses.dart';
import 'package:signal_app/services/session.dart';

/// `flutter run --dart-define=SIGNAL_DEV_SHELL=true`로 실행했을 때만 켜진다.
/// 앱 구글 로그인이 아직 없어서 가입 직후 화면(첫 실행 안내)과 로그인한 상태를 보려고 둔 개발용 입구로, 일반 빌드에는 보이지 않는다.
const devShell = bool.fromEnvironment('SIGNAL_DEV_SHELL');

void main() {
  addChartLicense();
  runApp(SignalApp(session: SessionStore(), devShell: devShell, splash: true, checkUpdate: true));
}
