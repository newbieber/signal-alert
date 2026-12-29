import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:signal_app/adapters/http/account_api.dart';
import 'package:signal_app/domain/account.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:signal_app/adapters/http/chart_api.dart';
import 'package:signal_app/adapters/storage/recent_stocks.dart';
import 'package:signal_app/services/account_service.dart';
import 'package:signal_app/services/chart_service.dart';
import 'package:signal_app/services/search_service.dart';
import 'package:signal_app/services/settings_service.dart';
import 'package:signal_app/adapters/http/search_api.dart';
import 'package:signal_app/adapters/http/settings_api.dart';
import 'package:signal_app/ui/stock/search_screen.dart';

import 'support/fake_settings_server.dart';

import 'package:signal_app/app/app.dart';
import 'package:signal_app/ui/common/notice.dart';
import 'package:signal_app/app/router.dart';
import 'package:signal_app/services/session.dart';

const _member = Member(
  provider: 'google',
  subject: 'sub-1',
  email: 'me@example.com',
  marketingOptIn: false,
  processingSuspended: false,
  ageAffirmedAt: '2026-11-10T00:00:00+09:00',
  chinaNoticeAt: null,
  policyVersion: '2026-10-22',
  createdAt: '2026-11-10T00:00:00+09:00',
  access: [],
);

/// 종목 상세가 서버를 부르지 않게 하는 가짜. 일봉 없는 빈 차트를 준다.
final _chartApi = ChartApi(
  client: MockClient(
    (_) async => http.Response(
      jsonEncode({
        'symbol': '005930',
        'name': '삼성전자',
        'market': 'KR',
        'is_listed': true,
        'currency': null,
        'candles': [],
        'next_before': null,
        'backfilled': false,
      }),
      200,
      headers: {'content-type': 'application/json; charset=utf-8'},
    ),
  ),
);

/// 검색이 서버를 부르지 않게 하는 가짜. 무엇을 찾든 삼성전자 하나를 준다.
final _searchApi = SearchApi(
  client: MockClient(
    (_) async => http.Response(
      jsonEncode({
        'results': [
          {'symbol': '005930', 'name': '삼성전자', 'market': 'KR', 'exchange': 'KOSPI', 'is_listed': true},
        ],
      }),
      200,
      headers: {'content-type': 'application/json; charset=utf-8'},
    ),
  ),
);

Future<SessionStore> _open(WidgetTester tester, {bool devShell = true, SessionStore? session}) async {
  final store = session ?? SessionStore();
  await tester.pumpWidget(
    SignalApp(
      session: store,
      accounts: AccountService(AccountApi()),
      charts: ChartService(_chartApi),
      searches: SearchService(_searchApi, RecentStocks()),
      settings: SettingsService(SettingsApi(client: FakeSettingsServer().client), store),
      chartView: (_) => const SizedBox(),
      devShell: devShell,
      locale: 'ko-KR',
      iphone: false,
    ),
  );
  await tester.pumpAndSettle();
  return store;
}

GoRouter _router(WidgetTester tester) => GoRouter.of(tester.element(find.byType(NavigationBar)));

Future<void> _skipIntro(WidgetTester tester) async {
  await tester.tap(find.text('다음'));
  await tester.pumpAndSettle();
  await tester.tap(find.text('다음'));
  await tester.pumpAndSettle();
  await tester.tap(find.text('시작하기'));
  await tester.pumpAndSettle();
}

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  test('로그인 전에도 둘러보기 화면은 들어가고, 기능 화면만 로그인으로 보낸다 (ADR-0026)', () {
    final session = SessionStore();
    for (final open in [
      '/home',
      '/home/search',
      '/home/stock/005930',
      '/watch',
      '/methods',
      '/settings',
      '/settings/policy',
      '/login',
    ]) {
      expect(entryFor(session, Uri.parse(open)), isNull, reason: open);
    }
    expect(entryFor(session, Uri.parse('/settings/privacy')), '/login?from=%2Fsettings%2Fprivacy');
    expect(entryFor(session, Uri.parse('/intro')), '/home');
  });

  test('로그인하면 가려던 곳으로, 가입 직후면 첫 실행 안내를 거쳐 가려던 곳으로 간다', () {
    final session = SessionStore()..signIn('t', _member, firstTime: false);
    expect(entryFor(session, Uri.parse('/login?from=/settings/privacy')), '/settings/privacy');
    expect(entryFor(session, Uri.parse('/login')), '/home');
    expect(entryFor(session, Uri.parse('/login?from=//evil.example')), '/home'); // 앱 밖 주소는 받지 않는다

    final fresh = SessionStore()..signIn('t', _member, firstTime: true);
    expect(entryFor(fresh, Uri.parse('/login?from=/home/stock/005930')), '/intro?from=%2Fhome%2Fstock%2F005930');
    expect(entryFor(fresh, Uri.parse('/home')), '/intro?from=%2Fhome');
    fresh.finishIntro();
    expect(entryFor(fresh, Uri.parse('/intro?from=/home/stock/005930')), '/home/stock/005930');
    expect(entryFor(fresh, Uri.parse('/intro')), '/home');
  });

  testWidgets('로그인하지 않아도 앱을 열면 둘러보는 홈이고, 관심 탭만 로그인 안내다', (tester) async {
    await _open(tester);
    expect(find.text('종목 이름이나 코드 검색'), findsOneWidget);
    expect(find.text('최근 본 종목'), findsOneWidget);
    expect(find.text('로그인'), findsNothing);
    expect(find.text(disclaimer), findsOneWidget);

    await tester.tap(find.text('관심'));
    await tester.pumpAndSettle();
    expect(find.text('로그인'), findsOneWidget);
    expect(find.textContaining('준비하고 있습니다'), findsOneWidget); // 아직 없는 기능을 있는 것처럼 보이지 않는다

    _router(tester).go('/home/stock/005930');
    await tester.pumpAndSettle();
    expect(find.text('005930 · 한국'), findsOneWidget);
  });

  testWidgets('로그인하지 않고 계정 관리를 열면 로그인으로 가고, 로그인하면 계정 관리로 돌아온다', (tester) async {
    final session = await _open(tester);
    await tester.tap(find.text('내 정보'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('계정 관리'));
    await tester.pumpAndSettle();
    expect(find.text('구글로 로그인'), findsOneWidget);

    session.signIn('t', _member, firstTime: false);
    await tester.pumpAndSettle();
    expect(find.text('이메일 me@example.com'), findsOneWidget);
  });

  testWidgets('로그인 화면을 닫으면 온 곳으로 돌아간다', (tester) async {
    await _open(tester);
    await tester.tap(find.text('내 정보'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('로그인'));
    await tester.pumpAndSettle();
    expect(find.text('구글로 로그인'), findsOneWidget);

    await tester.tap(find.byType(CloseButton));
    await tester.pumpAndSettle();
    expect(find.text('개인정보 처리방침'), findsOneWidget);
  });

  testWidgets('개발용 입구는 플래그가 없으면 보이지 않는다', (tester) async {
    await _open(tester, devShell: false);
    await tester.tap(find.text('관심'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('로그인'));
    await tester.pumpAndSettle();
    expect(find.text('구글로 로그인'), findsOneWidget);
    expect(find.text('로그인 없이 틀 보기 (개발용)'), findsNothing);
  });

  testWidgets('개발용 입구로 들어오면 첫 실행 안내 세 장 뒤에 가려던 매매법 탭과 탭 네 개가 보인다', (tester) async {
    await _open(tester);
    await tester.tap(find.text('관심'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('로그인'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('로그인 없이 틀 보기 (개발용)'));
    await tester.pumpAndSettle();
    expect(find.text('signal은 알려 주기만 합니다.'), findsOneWidget);
    await _skipIntro(tester);

    expect(_router(tester).state.matchedLocation, '/methods');
    final tabs = tester.widgetList<NavigationDestination>(find.byType(NavigationDestination)).map((tab) => tab.label);
    expect(tabs, ['홈', '관심', '매매법', '내 정보']);
    expect(find.text(disclaimer), findsOneWidget);
  });

  testWidgets('로그인한 회원은 안내 없이 홈으로, 관심 탭의 버튼은 매매법 탭으로 간다', (tester) async {
    await _open(tester, session: SessionStore()..signIn('t', _member, firstTime: false));
    expect(find.text('종목 이름이나 코드 검색'), findsOneWidget);
    await tester.tap(find.text('관심'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('매매법 고르기'));
    await tester.pumpAndSettle();
    expect(find.text('내 수치 정하기'), findsOneWidget);
    expect(_router(tester).state.matchedLocation, '/methods');
  });

  testWidgets('검색해서 결과를 누르면 종목 상세가 열리고, 다시 검색에 오면 최근 본 종목에 있다', (tester) async {
    await _open(tester);
    await tester.tap(find.text('종목 이름이나 코드 검색'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), '삼성');
    await tester.pump(const Duration(milliseconds: 400));
    await tester.pumpAndSettle();
    await tester.tap(find.text('삼성전자'));
    await tester.pumpAndSettle();
    expect(_router(tester).state.matchedLocation, '/home/stock/005930');
    expect(find.text('005930 · 한국'), findsOneWidget);

    _router(tester).go('/home/search');
    await tester.pumpAndSettle();
    expect(find.text('최근 본 종목'), findsOneWidget);
    expect(find.text('005930 · 한국'), findsOneWidget);
  });

  testWidgets('종목 상세로 바로 가도 탭이 남고, 뒤로 가면 홈이다', (tester) async {
    await _open(tester, session: SessionStore()..signIn('t', _member, firstTime: false));
    _router(tester).go('/home/stock/005930');
    await tester.pumpAndSettle();
    expect(find.text('005930 · 한국'), findsOneWidget);
    expect(find.byType(NavigationBar), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('종목 이름이나 코드 검색'), findsOneWidget);
  });

  testWidgets('다른 탭에 갔다 와도 홈 탭에 쌓인 화면이 남는다', (tester) async {
    await _open(tester, session: SessionStore()..signIn('t', _member, firstTime: false));
    await tester.tap(find.text('종목 이름이나 코드 검색'));
    await tester.pumpAndSettle();
    expect(find.byType(SearchScreen), findsOneWidget);

    await tester.tap(find.text('내 정보'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('홈'));
    await tester.pumpAndSettle();
    expect(find.byType(SearchScreen), findsOneWidget);

    // 지금 탭을 한 번 더 누르면 첫 화면으로 돌아간다.
    await tester.tap(find.text('홈'));
    await tester.pumpAndSettle();
    expect(find.text('종목 이름이나 코드 검색'), findsOneWidget);
  });

  testWidgets('내 정보 탭에서 계정 관리와 처리방침을 연다', (tester) async {
    await _open(tester, session: SessionStore()..signIn('t', _member, firstTime: false));
    await tester.tap(find.text('내 정보'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('계정 관리'));
    await tester.pumpAndSettle();
    expect(find.text('이메일 me@example.com'), findsOneWidget);
    expect(find.byType(NavigationBar), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.tap(find.text('개인정보 처리방침'));
    await tester.pumpAndSettle();
    expect(find.text('수집 항목과 목적'), findsOneWidget);
  });

  testWidgets('내 정보 탭에서 로그인 없이 공지와 도움말을 열고, 뒤로 가면 내 정보다', (tester) async {
    await _open(tester);
    await tester.tap(find.text('내 정보'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('공지와 도움말'));
    await tester.pumpAndSettle();
    // 화면 테스트에서는 서버가 없어서 불러오지 못한 상태가 보인다. 화면이 열렸는지만 확인한다.
    expect(find.text('다시 시도'), findsOneWidget);
    expect(find.byType(NavigationBar), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('개인정보 처리방침'), findsOneWidget);
  });

  testWidgets('미리보기에서는 계정 관리가 로그인을 요구하고, 나가면 로그인하지 않은 둘러보기로 돌아온다', (tester) async {
    final session = await _open(tester);
    session.enterPreview();
    session.finishIntro();
    await tester.pumpAndSettle();

    await tester.tap(find.text('내 정보'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('계정 관리'));
    await tester.pumpAndSettle();
    expect(find.text('로그인이 필요합니다.'), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.tap(find.text('미리보기 나가기'));
    await tester.pumpAndSettle();
    expect(find.text('로그인'), findsOneWidget); // 내 정보 탭의 로그인 버튼
    expect(find.byType(NavigationBar), findsOneWidget);
  });

  testWidgets('매매법 탭은 로그인 없이 열리고, 내 수치는 로그인한 뒤에 열린다', (tester) async {
    final session = await _open(tester);
    await tester.tap(find.text('매매법'));
    await tester.pumpAndSettle();
    expect(find.text('후지모토'), findsOneWidget);

    await tester.tap(find.text('내 수치 정하기'));
    await tester.pumpAndSettle();
    expect(find.text('구글로 로그인'), findsOneWidget);

    session.signIn('t', _member, firstTime: false);
    await tester.pumpAndSettle();
    expect(_router(tester).state.matchedLocation, '/methods/fujimoto');
    expect(find.text('어떤 때 알려 드릴까요?'), findsOneWidget);
  });
}
