import 'package:signal_app/domain/stock.dart';

/// 종목 검색 (서버 `GET /v1/symbols?q=`). 구현체는 adapters/http/search_api.dart.
abstract interface class StockSearch {
  /// 서버가 정한 순서 그대로(시작 일치 → 최근 30일 조회 수 → 이름순). 실패하면 SearchException.
  Future<List<FoundStock>> search(String query, {int limit = 20});
}
