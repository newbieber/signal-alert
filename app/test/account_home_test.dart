// 내 정보 열람에 저장한 수치가 보이는지 (ADR-0028, 면접 노트 Q14).
// 열람은 저장한 그대로만 보인다. 이름과 보일 값은 서버가 주고, 앱은 그리기만 한다.
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:signal_app/adapters/http/account_api.dart';
import 'package:signal_app/services/account_service.dart';
import 'package:signal_app/ui/settings/account_home.dart';

const _body = {
  'provider': 'google',
  'subject': 'sub-1',
  'email': null,
  'marketing_opt_in': false,
  'processing_suspended': false,
  'age_affirmed_at': '2026-11-10T00:00:00Z',
  'china_notice_at': null,
  'policy_version': '2026-11-20',
  'created_at': '2026-11-10T00:00:00Z',
  'access': [],
  'settings': [
    {
      'scope': 'fujimoto',
      'name': '후지모토 시게루',
      'overrides': [
        {'key': 'rsi_buy', 'name': 'RSI 매수, 이 값 이하', 'value': 25, 'text': '25'},
      ],
      'has_conditions': true,
      'alerts': null,
      'updated_at': '2026-11-20T03:00:00Z',
    },
    {
      'scope': 'account',
      'name': '계좌와 위험',
      'overrides': [
        {'key': 'risk_pct', 'name': '거래당 위험', 'value': 0.02, 'text': '2%'},
      ],
      'has_conditions': false,
      'alerts': null,
      'updated_at': '2026-11-20T03:00:00Z',
    },
  ],
};

AccountApi _api() => AccountApi(
  client: MockClient(
    (request) async =>
        http.Response(jsonEncode(_body), 200, headers: {'content-type': 'application/json; charset=utf-8'}),
  ),
);

void main() {
  test('열람 응답의 settings를 저장한 그대로 읽는다', () async {
    final member = await _api().view('t1');

    expect(member.settings.map((s) => s.scope), ['fujimoto', 'account']);
    final fujimoto = member.settings.first;
    expect(
      (fujimoto.name, fujimoto.overrides.single.name, fujimoto.overrides.single.text),
      ('후지모토 시게루', 'RSI 매수, 이 값 이하', '25'),
    );
    expect((fujimoto.hasConditions, fujimoto.alerts), (true, null));
    expect(member.settings.last.hasConditions, isFalse);
  });

  testWidgets('열람 화면은 바꾼 값만 보이고, 누르면 그 내 수치 화면으로 간다', (tester) async {
    final api = _api();
    final member = await api.view('t1');
    final opened = <String>[];
    await tester.pumpWidget(
      MaterialApp(
        home: AccountHome(
          accounts: AccountService(api),
          token: 't1',
          member: member,
          onMember: (_) {},
          onLeave: () {},
          onPolicy: () {},
          onSetting: opened.add,
        ),
      ),
    );
    await tester.scrollUntilVisible(find.text('거래당 위험 2%'), 200);

    expect(find.text('RSI 매수, 이 값 이하 25'), findsOneWidget);
    expect(find.text('알림 받을 조건 모든 조건'), findsOneWidget); // 매매법만. 계좌 값에는 조건 줄이 없다
    expect(find.textContaining('MACD'), findsNothing); // 기본값은 보이지 않는다

    await tester.tap(find.text('후지모토 시게루 · 바꾼 시각 2026-11-20T03:00:00Z'));
    expect(opened, ['fujimoto']);
  });

  test('settings가 없는 응답은 빈 목록으로 읽는다', () async {
    final old = Map<String, dynamic>.of(_body)..remove('settings');
    final api = AccountApi(
      client: MockClient((request) async => http.Response.bytes(utf8.encode(jsonEncode(old)), 200)),
    );

    expect((await api.view('t1')).settings, isEmpty);
  });
}
