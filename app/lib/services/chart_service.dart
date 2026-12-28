import 'package:signal_app/domain/market.dart';
import 'package:signal_app/ports/chart_source.dart';

/// 종목 상세 차트 유스케이스 (stock.md 4번, ADR-0023·0024).
///
/// - 처음 쪽(가장 최신 200봉)을 받는다.
/// - 과거로 밀면 next_before로 한 쪽씩 앞에 붙인다.
/// - 기간(1년·5년)을 고르면 그만큼 봉이 모일 때까지 과거를 받는다. 서버는 저장한 일봉만 읽어 토스 한도를 쓰지 않는다.
class ChartService {
  ChartService(this._source);

  final ChartSource _source;

  Future<ChartPage> first(String symbol) => _source.fetch(symbol);

  /// 목록에 보일 최근 일봉 몇 개. 서버는 `before`가 없는 요청만 "종목을 봤다"로 세고, 저장한 일봉이 없으면 토스를 부른다.
  /// 목록을 그리는 일은 둘 다 해당하지 않으므로, 아직 오지 않은 날짜를 `before`로 넘긴다 (ADR-0025).
  Future<ChartPage> glance(String symbol) =>
      _source.fetch(symbol, before: DateTime.now().toUtc().add(const Duration(days: 7)), limit: 20);

  /// [before]보다 과거 한 쪽.
  Future<ChartPage> older(String symbol, DateTime before) => _source.fetch(symbol, before: before);

  /// [candles] 앞에 과거 쪽을 붙여 [sessions]개가 넘거나 더 없을 때까지. 붙인 목록과 다음 커서를 돌려준다.
  /// 중간에 실패하면 그때까지 붙인 것을 돌려주지 않고 ChartException을 그대로 던진다.
  Future<({List<ChartCandle> candles, DateTime? nextBefore})> fillTo(
    String symbol,
    List<ChartCandle> candles,
    DateTime? nextBefore,
    int sessions,
  ) async {
    var all = candles;
    var cursor = nextBefore;
    while (all.length < sessions && cursor != null) {
      final page = await older(symbol, cursor);
      all = [...page.candles, ...all];
      cursor = page.nextBefore;
    }
    return (candles: all, nextBefore: cursor);
  }
}
