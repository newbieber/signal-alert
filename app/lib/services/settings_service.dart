import 'package:flutter/foundation.dart';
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

  final ValueNotifier<int> _saved = ValueNotifier(0);

  /// 저장했거나 로그인 상태가 바뀌었을 때 알린다. 이미 떠 있는 매매법 탭이 내 값을 다시 읽는 신호다.
  late final Listenable changes = Listenable.merge([_session, _saved]);

  /// 내 설정을 읽을 수 있는지. 미리보기는 로그인한 것처럼 보이지만 토큰이 없다.
  bool get canRead => _session.token.isNotEmpty;

  Future<List<ScopeDecl>> scopes() => _gateway.scopes();

  Future<SettingView> read(String scope) => _gateway.read(_token(), scope);

  Future<SettingView> save(ScopeDecl scope, Map<String, Object> values, List<String>? alerts) async {
    final view = await _gateway.save(_token(), scope.key, changedOnly(scope.parameters, values), alerts);
    _saved.value++;
    return view;
  }

  String _token() {
    final token = _session.token;
    if (token.isEmpty) throw SettingsException('로그인이 필요합니다.', status: 401);
    return token;
  }
}
