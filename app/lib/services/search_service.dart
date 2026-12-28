import 'package:flutter/foundation.dart';
import 'package:signal_app/domain/stock.dart';
import 'package:signal_app/ports/recent_stock_store.dart';
import 'package:signal_app/ports/stock_search.dart';

/// 검색과 최근 본 종목 유스케이스 (stock.md 3번).
///
/// - 검색어 앞뒤 공백은 지우고, 빈 말은 서버에 보내지 않는다.
/// - 최근 본 종목은 기기에만 둔다. 종목 상세가 열리면 [remember]로 넣는다.
/// 디바운스와 늦게 온 응답 버리기는 입력을 다루는 화면이 맡는다 (타이머·화면 상태라서).
class SearchService {
  SearchService(this._search, this._recent);

  final StockSearch _search;
  final RecentStockStore _recent;

  Future<List<FoundStock>> search(String query) async {
    final text = query.trim();
    if (text.isEmpty) return const [];
    return _search.search(text);
  }

  Future<List<FoundStock>> recent() => _recent.load();

  /// 최근 본 종목이 바뀔 때마다 하나씩 는다. 이미 떠 있는 홈이 목록을 다시 읽는 신호다.
  final ValueNotifier<int> recentChanged = ValueNotifier(0);

  Future<void> remember(FoundStock stock) async {
    await _recent.add(stock);
    recentChanged.value++;
  }
}
