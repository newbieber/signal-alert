import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:signal_app/adapters/http/server_base.dart';
import 'package:signal_app/domain/app_update.dart';
import 'package:signal_app/ports/update_gateway.dart';

/// 앱 버전 API 클라이언트 (`GET /v1/app-versions/{platform}`, ADR-0036). 로그인 없이 부른다.
/// 서버의 snake_case는 이 파일에서만 바꾼다 (conventions 7번).
class UpdateApi implements UpdateGateway {
  UpdateApi({this.base = serverBase, http.Client? client}) : _client = client ?? http.Client();

  final String base;
  final http.Client _client;

  @override
  Future<UpdateAdvice> check({required String platform, required String current}) async {
    final uri = Uri.parse('$base/v1/app-versions/$platform').replace(queryParameters: {'current': current});
    final http.Response response;
    try {
      response = await _client.get(uri);
    } catch (error) {
      throw const UpdateCheckException('서버에 연결하지 못했습니다.');
    }
    if (response.statusCode != 200) {
      throw UpdateCheckException('버전을 확인하지 못했습니다. (${response.statusCode})');
    }
    try {
      final body = jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
      // 모르는 값이 오면 막지 않는다. 새 판정 종류가 생겨도 옛 앱이 잠기지 않게 한다.
      final kind = switch (body['update'] as String) {
        'required' => UpdateKind.required,
        'recommended' => UpdateKind.recommended,
        _ => UpdateKind.none,
      };
      return UpdateAdvice(kind, storeUrl: body['store_url'] as String? ?? '');
    } catch (error) {
      throw const UpdateCheckException('응답 형식이 예상과 다릅니다.');
    }
  }
}
