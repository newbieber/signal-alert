import 'package:signal_app/domain/method_settings.dart';
import 'package:signal_app/ports/settings_gateway.dart';
import 'package:signal_app/services/session.dart';

/// 내 수치 유스케이스 (plan.md 12번 4단계, ADR-0028).
///
/// - 선언은 로그인 없이 받는다 (매매법 탭은 둘러보기 화면, ADR-0026).
/// - 내 설정은 로그인한 회원의 토큰으로 읽고 쓴다. 기본값과 같은 값은 빼고 바꾼 값만 보낸다.
class SettingsService {
  SettingsService(this._gateway, this._session);

  final SettingsGateway _gateway;
  final SessionStore _session;

  Future<List<ScopeDecl>> scopes() => _gateway.scopes();

  Future<SettingView> read(String scope) => _gateway.read(_token(), scope);

  Future<SettingView> save(ScopeDecl scope, Map<String, Object> values, List<String>? alerts) =>
      _gateway.save(_token(), scope.key, changedOnly(scope.parameters, values), alerts);

  String _token() {
    final token = _session.token;
    if (token.isEmpty) throw SettingsException('로그인이 필요합니다.', status: 401);
    return token;
  }
}
