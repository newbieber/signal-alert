import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:signal_app/adapters/http/chart_api.dart';
import 'package:signal_app/adapters/http/search_api.dart';
import 'package:signal_app/adapters/storage/recent_stocks.dart';
import 'package:signal_app/domain/stock.dart';
import 'package:signal_app/services/chart_service.dart';
import 'package:signal_app/services/search_service.dart';
import 'package:signal_app/ui/common/colors.dart';
import 'package:signal_app/ui/home/home_screen.dart';

const _samsung = FoundStock(symbol: '005930', name: '삼성전자', market: 'KR', isListed: true);
const _apple = FoundStock(symbol: 'AAPL', name: '애플', market: 'US', isListed: true);

Map<String, dynamic> _bar(String day, double close) => {
  'session_date': day,
  'open': close,
  'high': close,
  'low': close,
  'close': close,
  'volume': 1,
};

/// 삼성전자는 두 봉, 애플은 503을 준다.
ChartService _charts(List<Uri> asked) => ChartService(
  ChartApi(
    client: MockClient((request) async {
      asked.add(request.url);
      const json = {'content-type': 'application/json; charset=utf-8'};
      if (request.url.path.contains('AAPL')) return http.Response(jsonEncode({'detail': '없음'}), 503, headers: json);
      final body = {
        'symbol': '005930',
        'name': '삼성전자',
        'market': 'KR',
        'is_listed': true,
        'currency': 'KRW',
        'candles': [_bar('2026-01-05', 80000), _bar('2026-01-06', 78000)],
        'next_before': null,
        'backfilled': true,
      };
      return http.Response(jsonEncode(body), 200, headers: json);
    }),
  ),
);

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  testWidgets('본 종목이 생기면 떠 있는 홈에 마지막 종가와 등락률이 나타난다', (tester) async {
    final asked = <Uri>[];
    final searches = SearchService(SearchApi(), RecentStocks());
    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(searches: searches, charts: _charts(asked)),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.textContaining('아직 본 종목이 없습니다'), findsOneWidget);
    expect(asked, isEmpty);

    await searches.remember(_samsung);
    await tester.pumpAndSettle();
    expect(find.text('삼성전자'), findsOneWidget);
    expect(find.text('한국 · 1월 6일 마감'), findsOneWidget);
    expect(find.text('78,000원'), findsOneWidget);
    expect(tester.widget<Text>(find.text('-2.50%')).style!.color, downColor);
  });

  testWidgets('시세를 받지 못한 종목은 이름만 보인다', (tester) async {
    final searches = SearchService(SearchApi(), RecentStocks());
    await searches.remember(_apple);
    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(searches: searches, charts: _charts([])),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('애플'), findsOneWidget);
    expect(find.text('미국'), findsOneWidget);
    expect(find.textContaining('%'), findsNothing);
  });

  test('목록용 시세는 before를 붙여, 서버가 조회 수로 세지 않고 토스도 부르지 않게 한다', () async {
    final asked = <Uri>[];
    await _charts(asked).glance('005930');
    final before = asked.single.queryParameters['before'];
    expect(before, isNotNull);
    expect(DateTime.parse(before!).isAfter(DateTime.now()), isTrue);
  });
}
