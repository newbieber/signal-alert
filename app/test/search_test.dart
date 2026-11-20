import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:signal_app/adapters/storage/recent_stocks.dart';
import 'package:signal_app/adapters/http/search_api.dart';
import 'package:signal_app/domain/stock.dart';
import 'package:signal_app/services/search_service.dart';
import 'package:signal_app/ui/common/colors.dart';
import 'package:signal_app/ui/stock/search_screen.dart';

http.Response _results(List<Map<String, dynamic>> rows) =>
    http.Response(jsonEncode({'results': rows}), 200, headers: {'content-type': 'application/json; charset=utf-8'});

Map<String, dynamic> _row(String symbol, String name, {bool listed = true, String market = 'KR'}) => {
  'symbol': symbol,
  'name': name,
  'market': market,
  'exchange': market == 'KR' ? 'KOSPI' : 'AMEX',
  'is_listed': listed,
};

Future<void> _open(WidgetTester tester, SearchApi api) async {
  await tester.pumpWidget(MaterialApp(home: SearchScreen(searches: SearchService(api, RecentStocks()))));
  await tester.pumpAndSettle();
}

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  testWidgets('빠르게 치면 입력이 멈춘 뒤 한 번만 보낸다 (디바운스)', (tester) async {
    final asked = <String>[];
    final api = SearchApi(
      client: MockClient((request) async {
        asked.add(request.url.queryParameters['q']!);
        return _results([_row('005930', '삼성전자')]);
      }),
    );
    await _open(tester, api);

    for (final typed in ['ㅅ', '사', '삼', '삼ㅅ', '삼서', '삼성']) {
      await tester.enterText(find.byType(TextField), typed);
      await tester.pump(const Duration(milliseconds: 100));
    }
    await tester.pump(const Duration(milliseconds: 300));
    await tester.pumpAndSettle();

    expect(asked, ['삼성']);
    expect(find.text('삼성전자'), findsOneWidget);
  });

  testWidgets('늦게 온 옛 응답은 버린다', (tester) async {
    final slow = Completer<http.Response>();
    final api = SearchApi(
      client: MockClient((request) {
        if (request.url.queryParameters['q'] == '삼') return slow.future; // 느린 첫 요청
        return Future.value(_results([_row('005930', '삼성전자')]));
      }),
    );
    await _open(tester, api);

    await tester.enterText(find.byType(TextField), '삼');
    await tester.pump(const Duration(milliseconds: 350)); // "삼" 보냄
    await tester.enterText(find.byType(TextField), '삼성전자');
    await tester.pump(const Duration(milliseconds: 350)); // "삼성전자" 보냄, 먼저 돌아옴
    await tester.pumpAndSettle();
    slow.complete(_results([_row('028260', '삼성물산'), _row('006400', '삼성SDI')]));
    await tester.pumpAndSettle();

    expect(find.widgetWithText(ListTile, '삼성전자'), findsOneWidget);
    expect(find.widgetWithText(ListTile, '삼성물산'), findsNothing);
  });

  testWidgets('상장 폐지 종목은 같은 자리에 글자로 표시하고, 결과가 없으면 알린다', (tester) async {
    final api = SearchApi(
      client: MockClient((request) async {
        if (request.url.queryParameters['q'] == '없는종목') return _results([]);
        return _results([_row('009150', '삼성전기', listed: false), _row('005930', '삼성전자')]);
      }),
    );
    await _open(tester, api);

    await tester.enterText(find.byType(TextField), '삼성전');
    await tester.pump(const Duration(milliseconds: 350));
    await tester.pumpAndSettle();
    expect(find.text('009150 · 한국 · 상장 폐지'), findsOneWidget);
    expect(find.text('005930 · 한국'), findsOneWidget);
    final delisted = tester.widget<Text>(find.text('삼성전기'));
    expect(delisted.style?.color, ink2Color);

    await tester.enterText(find.byType(TextField), '없는종목');
    await tester.pump(const Duration(milliseconds: 350));
    await tester.pumpAndSettle();
    expect(find.text('찾는 종목이 없습니다.'), findsOneWidget);
  });

  testWidgets('실패하면 다시 시도할 수 있고, 지우면 최근 본 종목으로 돌아간다', (tester) async {
    await RecentStocks().add(const FoundStock(symbol: 'SOXL', name: '디렉시온 반도체 3배', market: 'US', isListed: true));
    var calls = 0;
    final api = SearchApi(
      client: MockClient((_) async {
        calls++;
        if (calls == 1) return http.Response('', 500);
        return _results([_row('005930', '삼성전자')]);
      }),
    );
    await _open(tester, api);
    expect(find.text('최근 본 종목'), findsOneWidget);
    expect(find.text('SOXL · 미국'), findsOneWidget);

    await tester.enterText(find.byType(TextField), '삼성');
    await tester.pump(const Duration(milliseconds: 350));
    await tester.pumpAndSettle();
    expect(find.text('검색하지 못했습니다. (500)'), findsOneWidget);
    await tester.tap(find.text('다시 시도'));
    await tester.pumpAndSettle();
    expect(find.text('삼성전자'), findsOneWidget);

    await tester.tap(find.byTooltip('지우기'));
    await tester.pumpAndSettle();
    expect(find.text('SOXL · 미국'), findsOneWidget);
  });

  test('최근 본 종목은 맨 앞에 넣고, 같은 종목은 한 번만, 최대 개수까지', () async {
    final recent = RecentStocks(limit: 3);
    for (final s in ['A', 'B', 'C', 'A', 'D']) {
      await recent.add(FoundStock(symbol: s, name: s, market: 'US', isListed: true));
    }
    expect([for (final s in await recent.load()) s.symbol], ['D', 'A', 'C']);
  });
}
