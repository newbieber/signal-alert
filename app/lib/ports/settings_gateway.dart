import 'package:signal_app/domain/method_settings.dart';

/// 수치 선언과 내 설정 (서버 `/v1/methods`, `/v1/me/settings/{scope}`). 구현체는 adapters/http/settings_api.dart.
/// 실패하면 SettingsException을 던진다. 내 설정은 로그인 토큰이 있어야 한다.
abstract interface class SettingsGateway {
  Future<List<ScopeDecl>> scopes();

  Future<SettingView> read(String token, String scope);

  /// 바꾼 값만 보낸다. alerts가 null이면 모든 조건.
  Future<SettingView> save(String token, String scope, Map<String, Object> overrides, List<String>? alerts);
}
