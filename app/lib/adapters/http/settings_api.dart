import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:signal_app/adapters/http/server_base.dart';
import 'package:signal_app/domain/method_settings.dart';
import 'package:signal_app/ports/settings_gateway.dart';

/// 내 수치 API 클라이언트 (ADR-0028). 서버의 snake_case는 이 파일에서만 바꾼다 (conventions 7번).
class SettingsApi implements SettingsGateway {
  SettingsApi({this.base = serverBase, http.Client? client}) : _client = client ?? http.Client();

  final String base;
  final http.Client _client;

  @override
  Future<List<ScopeDecl>> scopes() async {
    final body = await _send(() => _client.get(Uri.parse('$base/v1/methods')));
    return [for (final row in (body['scopes'] as List).cast<Map<String, dynamic>>()) _scope(row)];
  }

  @override
  Future<SettingView> read(String token, String scope) async {
    final body = await _send(() => _client.get(_settingUri(scope), headers: _auth(token)));
    return _view(body);
  }

  @override
  Future<SettingView> save(String token, String scope, Map<String, Object> overrides, List<String>? alerts) async {
    final body = await _send(
      () => _client.put(
        _settingUri(scope),
        headers: {..._auth(token), 'Content-Type': 'application/json'},
        body: jsonEncode({'overrides': overrides, 'alerts': alerts}),
      ),
    );
    return _view(body);
  }

  Uri _settingUri(String scope) => Uri.parse('$base/v1/me/settings/${Uri.encodeComponent(scope)}');

  Map<String, String> _auth(String token) => {'Authorization': 'Bearer $token'};

  Future<Map<String, dynamic>> _send(Future<http.Response> Function() call) async {
    final http.Response response;
    try {
      response = await call();
    } catch (error) {
      throw SettingsException('서버에 연결하지 못했습니다.');
    }
    Object? body;
    try {
      body = jsonDecode(utf8.decode(response.bodyBytes));
    } catch (error) {
      body = null;
    }
    if (response.statusCode != 200) {
      final map = body is Map ? body : const {};
      final problems = <String, String>{
        for (final p in (map['problems'] as List? ?? const []).cast<Map>()) p['key'] as String: p['message'] as String,
      };
      final detail = map['detail'] is String ? map['detail'] as String : '요청을 처리하지 못했습니다. (${response.statusCode})';
      throw SettingsException(detail, problems: problems, status: response.statusCode);
    }
    if (body is! Map<String, dynamic>) throw SettingsException('응답 형식이 예상과 다릅니다.');
    return body;
  }

  ScopeDecl _scope(Map<String, dynamic> row) => ScopeDecl(
    key: row['key'] as String,
    name: row['name'] as String,
    parameters: [
      for (final p in (row['parameters'] as List).cast<Map<String, dynamic>>())
        ParameterDecl(
          key: p['key'] as String,
          name: p['name'] as String,
          kind: ParameterKind.values.byName(p['kind'] as String),
          unit: p['unit'] as String,
          defaultValue: p['default'] as Object,
          minimum: (p['minimum'] as num?)?.toDouble(),
          maximum: (p['maximum'] as num?)?.toDouble(),
          choices: [
            for (final c in (p['choices'] as List).cast<Map<String, dynamic>>())
              Choice(c['value'] as String, c['label'] as String),
          ],
        ),
    ],
    conditions: [
      for (final c in (row['conditions'] as List).cast<Map<String, dynamic>>())
        ConditionDecl(key: c['key'] as String, side: c['side'] as String, name: c['name'] as String),
    ],
  );

  SettingView _view(Map<String, dynamic> body) {
    final updated = body['updated_at'] as String?;
    return SettingView(
      values: (body['values'] as Map).cast<String, Object>(),
      overrides: (body['overrides'] as Map).cast<String, Object>(),
      alerts: (body['alerts'] as List?)?.cast<String>(),
      updatedAt: updated == null ? null : DateTime.parse(updated),
    );
  }
}
