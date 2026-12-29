import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:signal_app/adapters/http/server_base.dart';
import 'package:signal_app/domain/support.dart';
import 'package:signal_app/ports/support_gateway.dart';

/// 공지와 도움말 API 클라이언트 (`GET /v1/notices`, `GET /v1/support`, ADR-0038). 로그인 없이 부른다.
/// 서버의 snake_case는 이 파일에서만 바꾼다 (conventions 7번).
class SupportApi implements SupportGateway {
  SupportApi({this.base = serverBase, http.Client? client}) : _client = client ?? http.Client();

  final String base;
  final http.Client _client;

  Future<Map<String, dynamic>> _get(String path) async {
    final http.Response response;
    try {
      response = await _client.get(Uri.parse('$base$path'));
    } catch (error) {
      throw const SupportException('서버에 연결하지 못했습니다. 잠시 뒤 다시 열어 주세요.');
    }
    if (response.statusCode != 200) {
      throw SupportException('불러오지 못했습니다. 잠시 뒤 다시 열어 주세요. (${response.statusCode})');
    }
    try {
      return jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
    } catch (error) {
      throw const SupportException('응답 형식이 예상과 다릅니다.');
    }
  }

  @override
  Future<List<Notice>> notices() async {
    final body = await _get('/v1/notices');
    try {
      return [
        for (final row in (body['notices'] as List).cast<Map<String, dynamic>>())
          Notice(
            id: row['id'] as int,
            title: row['title'] as String,
            body: row['body'] as String,
            startsAt: DateTime.parse(row['starts_at'] as String).toUtc(),
          ),
      ];
    } catch (error) {
      throw const SupportException('응답 형식이 예상과 다릅니다.');
    }
  }

  @override
  Future<SupportInfo> info() async {
    final body = await _get('/v1/support');
    try {
      return SupportInfo(
        contact: body['contact'] as String,
        faqs: [
          for (final row in (body['faqs'] as List).cast<Map<String, dynamic>>())
            Faq(row['question'] as String, row['answer'] as String),
        ],
      );
    } catch (error) {
      throw const SupportException('응답 형식이 예상과 다릅니다.');
    }
  }
}
