import 'package:signal_app/domain/market.dart';

/// 일봉 한 쪽을 받는 곳 (서버 `GET /v1/symbols/{symbol}/chart`). 구현체는 adapters/http/chart_api.dart.
abstract interface class ChartSource {
  /// before보다 이전(그 날은 빼고) 최근 limit개, 오래된 순. before가 없으면 가장 최신부터. 실패하면 ChartException.
  Future<ChartPage> fetch(String symbol, {DateTime? before, int limit = 200});
}
