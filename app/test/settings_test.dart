import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:signal_app/adapters/http/settings_api.dart';
import 'package:signal_app/domain/account.dart';
import 'package:signal_app/services/session.dart';
import 'package:signal_app/services/settings_service.dart';
import 'package:signal_app/ui/methods/methods_screen.dart';
import 'package:signal_app/ui/methods/setting_screen.dart';

import 'support/fake_settings_server.dart';

const _member = Member(
  provider: 'google',
  subject: 'sub-1',
  email: null,
  marketingOptIn: false,
  processingSuspended: false,
  ageAffirmedAt: '2026-11-10T00:00:00Z',
  chinaNoticeAt: null,
  policyVersion: '2026-10-22',
  createdAt: '2026-11-10T00:00:00Z',
  access: [],
);

SettingsService _service(FakeSettingsServer server, {bool signedIn = true}) {
  final session = SessionStore();
  if (signedIn) session.signIn('t1', _member, firstTime: false);
  return SettingsService(SettingsApi(client: server.client), session);
}

Future<void> _open(WidgetTester tester, Widget screen) async {
  await tester.pumpWidget(MaterialApp(home: screen));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('매매법 탭은 로그인 없이 대표 매매법과 기본 수치를 보여 준다', (tester) async {
    final server = FakeSettingsServer();
    await _open(tester, MethodsScreen(settings: _service(server, signedIn: false)));

    expect(find.text('후지모토'), findsOneWidget);
    expect(find.text('보는 지표: RSI'), findsOneWidget);
    expect(find.text('매수 조건 1'), findsOneWidget);
    expect(find.text('매도 조건 1'), findsOneWidget);
    expect(find.text('내 수치 정하기'), findsOneWidget); // 회원 값에는 버튼 대신 줄마다 값이 있다
    expect(find.text('입력 안 함'), findsOneWidget); // 계좌 크기 0
    expect(find.text('1%'), findsOneWidget); // 비율은 %로
    expect(server.requests.where((r) => r.url.path.contains('/me/')), isEmpty); // 로그인 전에는 내 값을 부르지 않는다

    expect(find.text('RSI 매수, 이 값 이하'), findsNothing);
    await tester.tap(find.text('기본 수치 보기'));
    await tester.pumpAndSettle();
    expect(find.text('RSI 매수, 이 값 이하'), findsOneWidget);
    expect(find.text('빠른 선'), findsOneWidget); // MACD 묶음 안에서는 앞 낱말을 뺀다
    expect(find.text('12일'), findsOneWidget);
  });

  testWidgets('매매법 탭의 회원 값은 저장하면 바로 바뀐다', (tester) async {
    final server = FakeSettingsServer();
    final settings = _service(server);
    await _open(tester, MethodsScreen(settings: settings));
    expect(find.text('1%'), findsOneWidget);

    final account = (await settings.scopes()).last;
    await settings.save(account, {'account_krw': 30000000, 'risk_pct': 0.02}, null);
    await tester.pumpAndSettle();
    expect(find.text('30,000,000원'), findsOneWidget);
    expect(find.text('2%'), findsOneWidget);
  });

  testWidgets('문장 속 숫자를 단추로 바꾸고, 최소·최대를 넘지 않는다', (tester) async {
    final server = FakeSettingsServer()
      ..saved['fujimoto'] = {
        'overrides': {'rsi_buy': 2},
        'alerts': null,
      };
    await _open(tester, SettingScreen(scopeKey: 'fujimoto', settings: _service(server)));
    expect(find.text('RSI 값이'), findsOneWidget);
    expect(find.text('이하일 때'), findsOneWidget);

    String shown() => tester.widget<TextField>(find.byKey(const ValueKey('field-rsi_buy'))).controller!.text;
    final less = find.byTooltip('RSI 매수, 이 값 이하 줄이기');
    await tester.tap(less);
    expect(shown(), '1');
    await tester.tap(less);
    expect(shown(), '1'); // 최소 1
    await tester.tap(find.byTooltip('RSI 매수, 이 값 이하 늘리기'));
    expect(shown(), '2');
  });

  testWidgets('내 수치는 기본값으로 채우고, 바꾼 값만 저장한다', (tester) async {
    final server = FakeSettingsServer();
    await _open(tester, SettingScreen(scopeKey: 'fujimoto', settings: _service(server)));

    expect(tester.widget<TextField>(find.byKey(const ValueKey('field-rsi_buy'))).controller!.text, '30');
    expect(find.text('기본 30'), findsOneWidget);

    await tester.enterText(find.byKey(const ValueKey('field-rsi_buy')), '25');
    await tester.tap(find.widgetWithText(SwitchListTile, 'RSI 매도')); // 매도 알림 끄기
    await tester.tap(find.text('저장'));
    await tester.pumpAndSettle();

    final put = server.requests.lastWhere((r) => r.method == 'PUT');
    expect(put.headers['Authorization'], 'Bearer t1');
    expect(jsonDecode(put.body), {
      'overrides': {'rsi_buy': 25},
      'alerts': ['rsi_buy'],
    });
    expect(find.text('저장했습니다.'), findsOneWidget);
  });

  testWidgets('서버가 거절하면 그 칸 아래에 문장을 보이고, 접어 두었으면 펼친다', (tester) async {
    final server = FakeSettingsServer();
    await _open(tester, SettingScreen(scopeKey: 'fujimoto', settings: _service(server)));

    await tester.tap(find.text('계산 기준'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const ValueKey('field-macd_fast')), '30');
    await tester.tap(find.text('계산 기준')); // 다시 접는다
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('field-macd_fast')), findsNothing);
    await tester.tap(find.text('저장'));
    await tester.pumpAndSettle();

    expect(find.text('MACD 빠른 선(30일)은(는) MACD 느린 선(26일)보다 작아야 합니다.'), findsOneWidget);
    expect(server.saved, isEmpty);
  });

  testWidgets('숫자가 아니면 보내지 않고 알린다', (tester) async {
    final server = FakeSettingsServer();
    await _open(tester, SettingScreen(scopeKey: 'fujimoto', settings: _service(server)));

    await tester.enterText(find.byKey(const ValueKey('field-rsi_buy')), '삼십');
    await tester.tap(find.text('저장'));
    await tester.pumpAndSettle();

    expect(find.text('RSI 매수, 이 값 이하에 숫자를 넣어 주세요.'), findsOneWidget);
    expect(server.requests.where((r) => r.method == 'PUT'), isEmpty);
  });

  testWidgets('회원 값: 비율은 %로 넣고 소수로 보내며, 알림 조건 칸은 없다', (tester) async {
    final server = FakeSettingsServer();
    await _open(tester, SettingScreen(scopeKey: 'account', settings: _service(server)));

    expect(find.text('매수 조건'), findsNothing);
    await tester.enterText(find.byKey(const ValueKey('field-risk_pct')), '2');
    await tester.enterText(find.byKey(const ValueKey('field-account_krw')), '30,000,000');
    await tester.tap(find.text('저장'));
    await tester.pumpAndSettle();

    final put = server.requests.lastWhere((r) => r.method == 'PUT');
    expect(jsonDecode(put.body), {
      'overrides': {'account_krw': 30000000, 'risk_pct': 0.02},
      'alerts': null,
    });
  });

  testWidgets('기본값으로 되돌리면 저장한 바꾼 값이 비워진다', (tester) async {
    final server = FakeSettingsServer()
      ..saved['fujimoto'] = {
        'overrides': {'rsi_buy': 25},
        'alerts': null,
      };
    await _open(tester, SettingScreen(scopeKey: 'fujimoto', settings: _service(server)));
    expect(tester.widget<TextField>(find.byKey(const ValueKey('field-rsi_buy'))).controller!.text, '25');

    await tester.tap(find.text('기본값으로 되돌리기'));
    await tester.pump();
    await tester.tap(find.text('저장'));
    await tester.pumpAndSettle();

    expect(jsonDecode(server.requests.lastWhere((r) => r.method == 'PUT').body)['overrides'], isEmpty);
  });
}
