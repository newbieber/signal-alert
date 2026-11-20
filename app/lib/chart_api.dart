import 'dart:convert';

import 'package:http/http.dart' as http;

/// 차트 API 클라이언트 (`GET /v1/symbols/{symbol}/chart`, ADR-0023).
///
/// 서버의 snake_case와 거래일 문자열(`YYYY-MM-DD`)은 이 파일에서만 바꾼다 (conventions 7번, 7-1 규칙 6).
/// 거래일은 순간이 아니라 그 시장의 날짜 이름표라서 시간대를 붙이지 않고 `DateTime.utc(년, 월, 일)`로 들고 있는다.
class ChartApiException implements Exception {
  ChartApiException(this.message, {this.status});

  final String message;
  final int? status;

  @override
  String toString() => message;
}

class ChartCandle {
  const ChartCandle({
    required this.sessionDate,
    required this.open,
    required this.high,
    required this.low,
    required this.close,
    required this.volume,
  });

  /// 그 시장 기준 거래일. 시각은 의미가 없다.
  final DateTime sessionDate;
  final double open;
  final double high;
  final double low;
  final double close;
  final int volume;
}

class ChartPage {
  const ChartPage({
    required this.symbol,
    required this.name,
    required this.market,
    required this.isListed,
    required this.currency,
    required this.candles,
    required this.nextBefore,
    required this.backfilled,
  });

  final String symbol;
  final String name;

  /// `KR` 또는 `US`.
  final String market;
  final bool isListed;
  final String? currency;

  /// 오래된 순.
  final List<ChartCandle> candles;

  /// 더 과거를 받을 때 `before`로 넘길 거래일. 더 없으면 null.
  final DateTime? nextBefore;

  /// false면 5년치를 아직 다 채우지 않았다(처음 연 종목). 서버 백필이 채운다.
  final bool backfilled;
}

/// `YYYY-MM-DD` ↔ 거래일. 차트 다리(stock_chart.dart)도 이 함수로 바꾼다.
DateTime parseSessionDate(String text) {
  final parts = text.split('-').map(int.parse).toList();
  return DateTime.utc(parts[0], parts[1], parts[2]);
}

String sessionDateText(DateTime day) =>
    '${day.year.toString().padLeft(4, '0')}-${day.month.toString().padLeft(2, '0')}-${day.day.toString().padLeft(2, '0')}';

/// 요청마다 붙일 헤더. 로그인했으면 `Authorization`, 그리고 `X-Device-Id`. 서버가 조회 수를 셀 때 "누가 봤나"를 거르는 데 쓴다.
typedef ChartHeaders = Future<Map<String, String>> Function();

class ChartApi {
  ChartApi({this.base = 'http://127.0.0.1:8010', http.Client? client, ChartHeaders? headers})
    : _client = client ?? http.Client(),
      _headers = headers;

  final String base;
  final http.Client _client;
  final ChartHeaders? _headers;

  Future<ChartPage> fetch(String symbol, {DateTime? before, int limit = 200}) async {
    final query = <String, String>{'limit': '$limit'};
    if (before != null) {
      query['before'] = sessionDateText(before);
    }
    final uri = Uri.parse('$base/v1/symbols/${Uri.encodeComponent(symbol)}/chart').replace(queryParameters: query);
    final http.Response response;
    try {
      final headers = await _headers?.call() ?? const <String, String>{};
      response = await _client.get(uri, headers: headers);
    } catch (error) {
      throw ChartApiException('서버에 연결하지 못했습니다.');
    }
    final body = _json(response);
    if (response.statusCode != 200) {
      final detail = body is Map && body['detail'] is String ? body['detail'] as String : null;
      throw ChartApiException(detail ?? '차트를 받지 못했습니다. (${response.statusCode})', status: response.statusCode);
    }
    if (body is! Map<String, dynamic>) {
      throw ChartApiException('응답 형식이 예상과 다릅니다.');
    }
    try {
      return _page(body);
    } catch (error) {
      throw ChartApiException('응답 형식이 예상과 다릅니다.');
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
