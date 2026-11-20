// 일봉 차트 데이터 (서버 차트 API의 모양을 앱 안 이름으로 바꾼 것). Flutter·http를 모른다.
//
// 거래일은 순간이 아니라 그 시장의 날짜 이름표라서 시간대를 붙이지 않고 `DateTime.utc(년, 월, 일)`로 들고 있는다.

/// 차트를 받지 못했다. message는 화면에 그대로 보여 줄 한국어 문장이다.
class ChartException implements Exception {
  ChartException(this.message, {this.status});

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

/// 기간 단추와 그 기간의 거래일 수 (한 해 약 250거래일).
enum ChartPeriod {
  threeMonths('3개월', 63),
  oneYear('1년', 250),
  fiveYears('5년', 1250);

  const ChartPeriod(this.label, this.sessions);

  final String label;
  final int sessions;
}
