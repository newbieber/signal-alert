import 'package:signal_app/domain/stock.dart';

/// 최근 본 종목을 기기에 두는 곳 (stock.md 3번, 서버로 보내지 않는다). 구현체는 adapters/storage/recent_stocks.dart.
abstract interface class RecentStockStore {
  Future<List<FoundStock>> load();

  /// 맨 앞에 넣는다. 같은 종목은 한 번만, 정한 개수까지.
  Future<void> add(FoundStock stock);
}
