import 'dart:convert';

import 'package:http/http.dart' as http;

/// 종목 검색 API 클라이언트 (`GET /v1/symbols?q=`, docs/screens/stock.md 3번). 로그인 없이 부른다 (ADR-0026).
/// 서버의 snake_case는 이 파일에서만 바꾼다 (conventions 7번).
class SearchApiException implements Exception {
  SearchApiException(this.message);

  final String message;

  @override
  String toString() => message;
}

class FoundStock {
  const FoundStock({required this.symbol, required this.name, required this.market, required this.isListed});

  final String symbol;
  final String name;

  /// `KR` 또는 `US`.
  final String market;
  final bool isListed;
}

class SearchApi {
  SearchApi({this.base = 'http://127.0.0.1:8010', http.Client? client}) : _client = client ?? http.Client();

  final String base;
  final http.Client _client;

  Future<List<FoundStock>> search(String query, {int limit = 20}) async {
    final uri = Uri.parse('$base/v1/symbols').replace(queryParameters: {'q': query, 'limit': '$limit'});
    final http.Response response;
    try {
      response = await _client.get(uri);
    } catch (error) {
      throw SearchApiException('서버에 연결하지 못했습니다.');
    }
    Object? body;
    try {
      body = jsonDecode(utf8.decode(response.bodyBytes));
    } catch (error) {
      body = null;
    }
    if (response.statusCode != 200) {
      final detail = body is Map && body['detail'] is String ? body['detail'] as String : null;
      throw SearchApiException(detail ?? '검색하지 못했습니다. (${response.statusCode})');
    }
    try {
      return [
        for (final row in ((body as Map)['results'] as List).cast<Map<String, dynamic>>())
          FoundStock(
            symbol: row['symbol'] as String,
            name: row['name'] as String,
            market: row['market'] as String,
            isListed: row['is_listed'] as bool,
          ),
      ];
    } catch (error) {
      throw SearchApiException('응답 형식이 예상과 다릅니다.');
    }
  }
}
