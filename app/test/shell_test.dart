import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import 'dart:convert';

import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:signal_app/account_api.dart';
import 'package:signal_app/chart_api.dart';
import 'package:signal_app/main.dart';
import 'package:signal_app/notice.dart';
import 'package:signal_app/router.dart';
import 'package:signal_app/session.dart';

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

Future<SessionStore> _open(WidgetTester tester, {bool devShell = true, SessionStore? session}) async {
  final store = session ?? SessionStore();
  await tester.pumpWidget(
    SignalApp(
      session: store,
      api: AccountApi(),
      chartApi: _chartApi,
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
  test('로그인 전에는 어느 주소든 로그인 화면으로 간다', () {
    final session = SessionStore();
    expect(entryFor(session, '/home/stock/005930'), '/login');
    expect(entryFor(session, '/login'), isNull);
  });

  test('가입 직후에는 첫 실행 안내를 먼저, 끝나면 홈으로 간다', () {
    final session = SessionStore()..signIn('t', _member, firstTime: true);
    expect(entryFor(session, '/home'), '/intro');
    session.finishIntro();
    expect(entryFor(session, '/intro'), '/home');
    expect(entryFor(session, '/home/stock/005930'), isNull);
  });

  testWidgets('개발용 입구는 플래그가 없으면 보이지 않는다', (tester) async {
    await _open(tester, devShell: false);
    expect(find.text('구글로 로그인'), findsOneWidget);
    expect(find.text('로그인 없이 틀 보기 (개발용)'), findsNothing);
  });

  testWidgets('개발용 입구로 들어오면 첫 실행 안내 세 장 뒤에 홈과 탭 세 개가 보인다', (tester) async {
    await _open(tester);
    await tester.tap(find.text('로그인 없이 틀 보기 (개발용)'));
    await tester.pumpAndSettle();
    expect(find.text('signal은 알려 주기만 합니다.'), findsOneWidget);
    await _skipIntro(tester);

    expect(find.text('내 종목'), findsWidgets);
    expect(find.text('매매법'), findsOneWidget);
    expect(find.text('설정'), findsOneWidget);
    expect(find.text('종목 이름이나 코드 검색'), findsOneWidget);
    expect(find.text('먼저 매매법을 고르고 내 수치를 정하세요'), findsOneWidget);
    expect(find.text('거래량 많은 종목'), findsOneWidget);
    expect(find.text(disclaimer), findsOneWidget);
  });

  testWidgets('로그인한 회원은 안내 없이 홈으로, 빈 화면의 버튼은 매매법 탭으로 간다', (tester) async {
    await _open(tester, session: SessionStore()..signIn('t', _member, firstTime: false));
    expect(find.text('먼저 매매법을 고르고 내 수치를 정하세요'), findsOneWidget);
    await tester.tap(find.text('매매법 고르기'));
    await tester.pumpAndSettle();
    expect(find.text('매매법 목록과 내 수치는 4단계에서 붙입니다.'), findsOneWidget);
    expect(_router(tester).state.matchedLocation, '/methods');
  });

  testWidgets('검색 자리에서 종목 코드를 넣으면 종목 상세가 열린다 (2단계 검색 전 임시)', (tester) async {
    await _open(tester, session: SessionStore()..signIn('t', _member, firstTime: false));
    await tester.tap(find.text('종목 이름이나 코드 검색'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), '005930');
    await tester.tap(find.text('종목 상세 열기'));
    await tester.pumpAndSettle();
    expect(_router(tester).state.matchedLocation, '/home/stock/005930');
    expect(find.text('삼성전자  005930'), findsOneWidget);
  });

  testWidgets('종목 상세로 바로 가도 탭이 남고, 뒤로 가면 홈이다', (tester) async {
    await _open(tester, session: SessionStore()..signIn('t', _member, firstTime: false));
    _router(tester).go('/home/stock/005930');
    await tester.pumpAndSettle();
    expect(find.text('삼성전자  005930'), findsOneWidget);
    expect(find.byType(NavigationBar), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();
    expect(find.text('종목 이름이나 코드 검색'), findsOneWidget);
  });

  testWidgets('다른 탭에 갔다 와도 내 종목 탭에 쌓인 화면이 남는다', (tester) async {
    await _open(tester, session: SessionStore()..signIn('t', _member, firstTime: false));
    await tester.tap(find.text('종목 이름이나 코드 검색'));
    await tester.pumpAndSettle();
    expect(find.text('종목 검색'), findsOneWidget);

    await tester.tap(find.text('설정'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('내 종목'));
    await tester.pumpAndSettle();
    expect(find.text('종목 검색'), findsOneWidget);

    // 지금 탭을 한 번 더 누르면 첫 화면으로 돌아간다.
    await tester.tap(find.text('내 종목'));
    await tester.pumpAndSettle();
    expect(find.text('종목 이름이나 코드 검색'), findsOneWidget);
  });

  testWidgets('설정 탭에서 내 정보와 처리방침을 연다', (tester) async {
    await _open(tester, session: SessionStore()..signIn('t', _member, firstTime: false));
    await tester.tap(find.text('설정'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('내 정보'));
    await tester.pumpAndSettle();
    expect(find.text('이메일 me@example.com'), findsOneWidget);
    expect(find.byType(NavigationBar), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.tap(find.text('개인정보 처리방침'));
    await tester.pumpAndSettle();
    expect(find.text('수집 항목과 목적'), findsOneWidget);
  });

  testWidgets('미리보기에서는 내 정보가 로그인을 요구하고, 나가면 로그인 화면이다', (tester) async {
    final session = await _open(tester);
    session.enterPreview();
    session.finishIntro();
    await tester.pumpAndSettle();

    await tester.tap(find.text('설정'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('내 정보'));
    await tester.pumpAndSettle();
    expect(find.text('로그인이 필요합니다.'), findsOneWidget);

    await tester.pageBack();
    await tester.pumpAndSettle();
    await tester.tap(find.text('미리보기 나가기'));
    await tester.pumpAndSettle();
    expect(find.text('구글로 로그인'), findsOneWidget);
    expect(find.byType(NavigationBar), findsNothing);
  });
}
