import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';
import 'package:signal_app/domain/stock.dart';
import 'package:signal_app/ports/recent_stock_store.dart';

/// 최근 본 종목 (docs/screens/stock.md 3번). **기기에만** 저장하고 서버로 보내지 않는다 (회원 정보가 늘지 않게).
/// 종목 상세가 열리면 맨 앞에 넣고, 같은 종목은 한 번만, 최대 [limit]개.
class RecentStocks implements RecentStockStore {
  RecentStocks({this.limit = 10});

  static const _key = 'signal.recent_stocks';
  final int limit;

  @override
  Future<List<FoundStock>> load() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getStringList(_key) ?? const [];
    final items = <FoundStock>[];
    for (final line in raw) {
      try {
        final row = jsonDecode(line) as Map<String, dynamic>;
        items.add(
          FoundStock(
            symbol: row['symbol'] as String,
            name: row['name'] as String,
            market: row['market'] as String,
            isListed: row['is_listed'] as bool? ?? true,
          ),
        );
      } catch (error) {
        // 깨진 줄은 건너뛴다. 기기 저장 값이라 앱 버전이 바뀌면 모양이 달라질 수 있다.
      }
    }
    return items;
  }

  @override
  Future<void> add(FoundStock stock) async {
    final kept = (await load()).where((item) => item.symbol != stock.symbol).take(limit - 1);
    final prefs = await SharedPreferences.getInstance();
    await prefs.setStringList(_key, [
      for (final item in [stock, ...kept])
        jsonEncode({'symbol': item.symbol, 'name': item.name, 'market': item.market, 'is_listed': item.isListed}),
    ]);
  }
}
