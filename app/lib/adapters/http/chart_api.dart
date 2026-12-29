import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:signal_app/adapters/http/server_base.dart';
import 'package:signal_app/domain/market.dart';
import 'package:signal_app/ports/chart_source.dart';

/// 차트 API 클라이언트 (`GET /v1/symbols/{symbol}/chart`, ADR-0023).
///
/// 서버의 snake_case와 거래일 문자열(`YYYY-MM-DD`)은 이 파일에서만 바꾼다 (conventions 7번, 7-1 규칙 6).
/// 거래일 변환은 domain/market.dart의 parseSessionDate·sessionDateText를 쓴다.

/// 요청마다 붙일 헤더. 로그인했으면 `Authorization`, 그리고 `X-Device-Id`. 서버가 조회 수를 셀 때 "누가 봤나"를 거르는 데 쓴다.
typedef ChartHeaders = Future<Map<String, String>> Function();

class ChartApi implements ChartSource {
  ChartApi({this.base = serverBase, http.Client? client, this.headers}) : _client = client ?? http.Client();

  final String base;
  final http.Client _client;

  /// 요청마다 붙일 헤더 (로그인 토큰, 기기 ID).
  final ChartHeaders? headers;

  @override
  Future<ChartPage> fetch(String symbol, {DateTime? before, int limit = 200}) async {
    final query = <String, String>{'limit': '$limit'};
    if (before != null) {
      query['before'] = sessionDateText(before);
    }
    final uri = Uri.parse('$base/v1/symbols/${Uri.encodeComponent(symbol)}/chart').replace(queryParameters: query);
    final http.Response response;
    try {
      final sent = await headers?.call() ?? const <String, String>{};
      response = await _client.get(uri, headers: sent);
    } catch (error) {
      throw ChartException('서버에 연결하지 못했습니다.');
    }
    final body = _json(response);
    if (response.statusCode != 200) {
      final detail = body is Map && body['detail'] is String ? body['detail'] as String : null;
      throw ChartException(detail ?? '차트를 받지 못했습니다. (${response.statusCode})', status: response.statusCode);
    }
    if (body is! Map<String, dynamic>) {
      throw ChartException('응답 형식이 예상과 다릅니다.');
    }
    try {
      return _page(body);
    } catch (error) {
      throw ChartException('응답 형식이 예상과 다릅니다.');
    }
  }

  ChartPage _page(Map<String, dynamic> body) {
    final candles = (body['candles'] as List)
        .cast<Map<String, dynamic>>()
        .map(
          (row) => ChartCandle(
            sessionDate: parseSessionDate(row['session_date'] as String),
            open: (row['open'] as num).toDouble(),
            high: (row['high'] as num).toDouble(),
            low: (row['low'] as num).toDouble(),
            close: (row['close'] as num).toDouble(),
            volume: (row['volume'] as num).toInt(),
          ),
        )
        .toList();
    final next = body['next_before'] as String?;
    return ChartPage(
      symbol: body['symbol'] as String,
      name: body['name'] as String,
      market: body['market'] as String,
      isListed: body['is_listed'] as bool,
      currency: body['currency'] as String?,
      candles: candles,
      nextBefore: next == null ? null : parseSessionDate(next),
      backfilled: body['backfilled'] as bool,
    );
  }

  Object? _json(http.Response response) {
    if (response.body.isEmpty) {
      return null;
    }
    try {
      return jsonDecode(utf8.decode(response.bodyBytes));
    } catch (error) {
      return null;
    }
  }
}
