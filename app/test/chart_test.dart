import 'dart:convert';
import 'dart:math';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:signal_app/adapters/http/chart_api.dart';
import 'package:signal_app/adapters/http/search_api.dart';
import 'package:signal_app/adapters/storage/recent_stocks.dart';
import 'package:signal_app/domain/market.dart';
import 'package:signal_app/services/chart_service.dart';
import 'package:signal_app/services/search_service.dart';
import 'package:signal_app/adapters/storage/device_id.dart';
import 'package:signal_app/ui/stock/chart_view.dart';
import 'package:signal_app/ui/stock/web_chart.dart';
import 'package:signal_app/ui/common/format.dart';
import 'package:signal_app/ui/stock/stock_screen.dart';

Map<String, dynamic> _bar(String day, double close) => {
  'session_date': day,
  'open': 71600,
  'high': 72300,
  'low': 71500,
  'close': close,
  'volume': 3521000,
};

/// 거래일 n개. 2026-01-01부터 하루씩 (주말은 상관없음).
List<String> _days(int n, {DateTime? from}) {
  final start = from ?? DateTime.utc(2026);
  return [for (var i = 0; i < n; i++) sessionDateText(start.add(Duration(days: i)))];
}

Map<String, dynamic> _page(List<String> days, {String? nextBefore, bool backfilled = true}) => {
  'symbol': '005930',
  'name': '삼성전자',
  'market': 'KR',
  'is_listed': true,
  'currency': 'KRW',
  'candles': [for (final d in days) _bar(d, 72000)],
  'next_before': nextBefore,
  'backfilled': backfilled,
};

/// 서버처럼 before 이전(그 날은 빼고) limit개를 주는 가짜.
ChartApi _server(List<String> all, {bool backfilled = true, List<Uri>? asked}) {
  return ChartApi(
    client: MockClient((request) async {
      asked?.add(request.url);
      final before = request.url.queryParameters['before'];
      final limit = int.parse(request.url.queryParameters['limit']!);
      final eligible = before == null ? all : all.where((d) => d.compareTo(before) < 0).toList();
      final page = eligible.length > limit ? eligible.sublist(eligible.length - limit) : eligible;
      final more = eligible.length > limit;
      return http.Response(
        jsonEncode(_page(page, nextBefore: more ? page.first : null, backfilled: backfilled)),
        200,
        headers: {'content-type': 'application/json; charset=utf-8'},
      );
    }),
  );
}

class _FakeChart {
  final seen = <ChartViewProps>[];

  ChartViewBuilder get builder => (props) {
    seen.add(props);
    return const SizedBox.expand(key: Key('chart'));
  };

  ChartViewProps get last => seen.last;
}

Future<void> _open(WidgetTester tester, ChartApi api, _FakeChart chart) async {
  await tester.pumpWidget(
    MaterialApp(
      home: StockScreen(
        symbol: '005930',
        charts: ChartService(api),
        searches: SearchService(SearchApi(), RecentStocks()),
        chartView: chart.builder,
      ),
    ),
  );
  await tester.pumpAndSettle();
}

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  group('ChartApi', () {
    test('보낸 before는 거래일 문자열이고, 받은 거래일은 날짜로 바꾼다', () async {
      final asked = <Uri>[];
      final api = _server(_days(450), asked: asked);
      final first = await api.fetch('005930');
      final second = await api.fetch('005930', before: first.nextBefore);

      expect(asked.first.path, '/v1/symbols/005930/chart');
      expect(asked.first.queryParameters, {'limit': '200'});
      expect(asked.last.queryParameters['before'], sessionDateText(first.nextBefore!));
      expect(first.candles.first.sessionDate, DateTime.utc(2026).add(const Duration(days: 250)));
      expect(second.candles.last.sessionDate.isBefore(first.candles.first.sessionDate), isTrue);
      expect(first.name, '삼성전자');
    });

    test('서버의 detail을 그대로 오류 문장으로 쓴다', () async {
      final api = ChartApi(
        client: MockClient(
          (_) async => http.Response(
            jsonEncode({'detail': '시세를 받지 못했습니다. 잠시 뒤 다시 시도해 주세요.'}),
            503,
            headers: {'content-type': 'application/json; charset=utf-8'},
          ),
        ),
      );
      expect(
        () => api.fetch('005930'),
        throwsA(isA<ChartException>().having((e) => e.message, 'message', '시세를 받지 못했습니다. 잠시 뒤 다시 시도해 주세요.')),
      );
    });
  });

  group('조회 수용 헤더 (ADR-0025)', () {
    test('차트 요청에 로그인 토큰과 기기 ID를 붙인다', () async {
      final seen = <Map<String, String>>[];
      final api = ChartApi(
        client: MockClient((request) async {
          seen.add(request.headers);
          return http.Response(
            jsonEncode(_page(_days(1))),
            200,
            headers: {'content-type': 'application/json; charset=utf-8'},
          );
        }),
        headers: () async => {'Authorization': 'Bearer t1', 'X-Device-Id': 'abc'},
      );
      await api.fetch('005930');
      expect(seen.single['Authorization'], 'Bearer t1');
      expect(seen.single['X-Device-Id'], 'abc');
    });

    test('기기 ID는 처음 한 번 만들어 저장하고, 다음부터는 같은 값을 쓴다', () async {
      SharedPreferences.setMockInitialValues({});
      DeviceId.forgetForTest();
      final first = await DeviceId().load();
      DeviceId.forgetForTest();
      final again = await DeviceId().load();
      expect(first, matches(RegExp(r'^[0-9a-f]{32}$')));
      expect(again, first);
      expect(DeviceId.generate(Random(1)), isNot(DeviceId.generate(Random(2))));
    });
  });

  group('종목 상세', () {
    testWidgets('가격과 전일 대비, 기준일, 3개월 기간으로 차트를 그린다', (tester) async {
      final chart = _FakeChart();
      final days = _days(5);
      final api = ChartApi(
        client: MockClient((_) async {
          final body = _page(days);
          (body['candles'] as List)[3]['close'] = 70500;
          return http.Response(jsonEncode(body), 200, headers: {'content-type': 'application/json; charset=utf-8'});
        }),
      );
      await _open(tester, api, chart);

      expect(find.text('삼성전자'), findsOneWidget);
      expect(find.text('005930 · 한국'), findsOneWidget);
      expect(find.text('72,000원'), findsOneWidget);
      expect(find.text('+1,500원 (+2.13%)'), findsOneWidget);
      expect(find.text('1월 5일 장 마감 기준'), findsOneWidget);
      expect(chart.last.candles.length, 5);

      // 차트 아래에 마지막 거래일의 시세
      await tester.scrollUntilVisible(find.text('3,521,000주'), 200, scrollable: find.byType(Scrollable).first);
      expect(find.text('1월 5일 시세'), findsOneWidget);
      expect(find.text('71,600원'), findsOneWidget);
      expect(find.text('72,300원'), findsOneWidget);
      expect(find.text('71,500원'), findsOneWidget);
      expect(chart.last.visibleLast, ChartPeriod.threeMonths.sessions);
      expect(chart.last.hasOlder, isFalse);
    });

    testWidgets('과거 끝까지 밀면 다음 쪽을 앞에 붙인다', (tester) async {
      final chart = _FakeChart();
      await _open(tester, _server(_days(450)), chart);
      expect(chart.last.candles.length, 200);

      final request = chart.last.viewRequest;
      chart.last.onNeedOlder();
      await tester.pumpAndSettle();

      expect(chart.last.candles.length, 400);
      expect(chart.last.candles.first.sessionDate, DateTime.utc(2026).add(const Duration(days: 50)));
      expect(chart.last.hasOlder, isTrue);
      expect(chart.last.viewRequest, request); // 밀어서 붙일 때는 보던 자리를 바꾸지 않는다
    });

    testWidgets('5년을 누르면 그만큼 과거를 받은 뒤 기간을 다시 맞춘다', (tester) async {
      final chart = _FakeChart();
      await _open(tester, _server(_days(1300)), chart);
      final request = chart.last.viewRequest;

      await tester.tap(find.text('5년'));
      await tester.pumpAndSettle();

      expect(chart.last.candles.length, greaterThanOrEqualTo(ChartPeriod.fiveYears.sessions));
      expect(chart.last.visibleLast, ChartPeriod.fiveYears.sessions);
      expect(chart.last.viewRequest, greaterThan(request));
    });

    testWidgets('5년치를 아직 다 채우지 않았으면 알린다', (tester) async {
      await _open(tester, _server(_days(199), backfilled: false), _FakeChart());
      expect(find.text('과거 일봉을 채우는 중입니다. 지금은 최근 일봉만 보입니다.'), findsOneWidget);
    });

    testWidgets('처음 여는 종목에서 시세를 못 받으면 다시 시도할 수 있다', (tester) async {
      var calls = 0;
      final api = ChartApi(
        client: MockClient((_) async {
          calls++;
          if (calls == 1) {
            return http.Response(
              jsonEncode({'detail': '시세를 받지 못했습니다. 잠시 뒤 다시 시도해 주세요.'}),
              503,
              headers: {'content-type': 'application/json; charset=utf-8'},
            );
          }
          return http.Response(
            jsonEncode(_page(_days(3))),
            200,
            headers: {'content-type': 'application/json; charset=utf-8'},
          );
        }),
      );
      final chart = _FakeChart();
      await _open(tester, api, chart);
      expect(find.text('시세를 받지 못했습니다. 잠시 뒤 다시 시도해 주세요.'), findsOneWidget);
      expect(chart.seen, isEmpty);

      await tester.tap(find.text('다시 시도'));
      await tester.pumpAndSettle();
      expect(chart.last.candles.length, 3);
    });
  });

  group('차트 다리', () {
    ChartCandle c(String day) =>
        ChartCandle(sessionDate: parseSessionDate(day), open: 1, high: 1, low: 1, close: 1, volume: 1);

    test('앞에 과거가 붙었을 때만 붙은 수를 센다', () {
      final drawn = [c('2026-01-03'), c('2026-01-04')];
      expect(prependedCountForTest(drawn, [c('2026-01-01'), c('2026-01-02'), ...drawn]), 2);
      expect(prependedCountForTest(drawn, [c('2026-01-03'), c('2026-01-04'), c('2026-01-05')]), 0);
      expect(prependedCountForTest(const [], drawn), 0);
    });
  });

  test('가격 표기', () {
    expect(formatPrice(1234567, 'KRW'), '1,234,567원');
    expect(formatPrice(-1500, 'KRW'), '-1,500원');
    expect(formatPrice(1234.5, 'USD'), r'$1,234.50');
  });
}
