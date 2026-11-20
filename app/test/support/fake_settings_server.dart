import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

/// 테스트용 내 수치 서버 (`/v1/methods`, `/v1/me/settings/{scope}`). 서버의 응답 모양과 규칙 일부를 흉내 낸다.
///
/// - 후지모토: RSI 매수 30(1~99), RSI 매도 70, MACD 빠른 선 12 < 느린 선 26, 조건 두 개
/// - account: 원화 계좌 0, 거래당 위험 1%(비율)
/// 저장은 바꾼 값만 기억하고, macd_fast ≥ macd_slow이면 422와 칸 문장을 준다.
class FakeSettingsServer {
  final saved = <String, Map<String, dynamic>>{};
  final requests = <http.Request>[];

  static const _scopes = [
    {
      'key': 'fujimoto',
      'name': '후지모토',
      'parameters': [
        {
          'key': 'rsi_buy',
          'name': 'RSI 매수, 이 값 이하',
          'kind': 'number',
          'unit': '',
          'default': 30,
          'minimum': 1,
          'maximum': 99,
          'choices': [],
        },
        {
          'key': 'macd_fast',
          'name': 'MACD 빠른 선',
          'kind': 'integer',
          'unit': '일',
          'default': 12,
          'minimum': 2,
          'maximum': 100,
          'choices': [],
        },
        {
          'key': 'macd_slow',
          'name': 'MACD 느린 선',
          'kind': 'integer',
          'unit': '일',
          'default': 26,
          'minimum': 2,
          'maximum': 100,
          'choices': [],
        },
      ],
      'rules': [
        {'smaller': 'macd_fast', 'larger': 'macd_slow'},
      ],
      'conditions': [
        {'key': 'rsi_buy', 'side': 'buy', 'name': 'RSI 매수'},
        {'key': 'rsi_sell', 'side': 'sell', 'name': 'RSI 매도'},
      ],
    },
    {
      'key': 'account',
      'name': '계좌와 위험',
      'parameters': [
        {
          'key': 'account_krw',
          'name': '원화 계좌 크기',
          'kind': 'number',
          'unit': '원',
          'default': 0,
          'minimum': 0,
          'maximum': null,
          'choices': [],
        },
        {
          'key': 'risk_pct',
          'name': '거래당 위험',
          'kind': 'ratio',
          'unit': '',
          'default': 0.01,
          'minimum': 0.001,
          'maximum': 0.05,
          'choices': [],
        },
      ],
      'rules': [],
      'conditions': [],
    },
  ];

  http.Client get client => MockClient((request) async {
    requests.add(request);
    final path = request.url.path;
    if (path == '/v1/methods') return _json({'scopes': _scopes});
    final scope = path.split('/').last;
    final declared = _scopes.firstWhere((s) => s['key'] == scope);
    final defaults = {for (final p in (declared['parameters'] as List).cast<Map>()) p['key'] as String: p['default']};
    if (request.headers['Authorization'] == null) return _json({'detail': '로그인이 필요합니다.'}, 401);
    if (request.method == 'PUT') {
      final body = jsonDecode(request.body) as Map<String, dynamic>;
      final overrides = (body['overrides'] as Map).cast<String, dynamic>();
      final merged = {...defaults, ...overrides};
      if (scope == 'fujimoto' && (merged['macd_fast'] as num) >= (merged['macd_slow'] as num)) {
        const message = 'MACD 빠른 선(30일)은(는) MACD 느린 선(26일)보다 작아야 합니다.';
        return _json({
          'detail': message,
          'problems': [
            {'key': 'macd_fast', 'message': message},
          ],
        }, 422);
      }
      saved[scope] = {'overrides': overrides, 'alerts': body['alerts']};
    }
    final stored = saved[scope];
    final overrides = (stored?['overrides'] as Map<String, dynamic>?) ?? {};
    return _json({
      'scope': scope,
      'values': {...defaults, ...overrides},
      'overrides': overrides,
      'alerts': stored?['alerts'],
      'updated_at': stored == null ? null : '2026-11-20T03:00:00Z',
    });
  });

  http.Response _json(Object body, [int status = 200]) =>
      http.Response(jsonEncode(body), status, headers: {'content-type': 'application/json; charset=utf-8'});
}
