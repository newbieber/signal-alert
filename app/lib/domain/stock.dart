// 검색 결과·최근 본 종목 한 줄. Flutter·http를 모른다.

/// 검색하지 못했다. message는 화면에 그대로 보여 줄 한국어 문장이다.
class SearchException implements Exception {
  SearchException(this.message);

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
