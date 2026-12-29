import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:signal_app/adapters/http/account_api.dart';
import 'package:signal_app/domain/account.dart';
import 'package:signal_app/services/account_service.dart';
import 'package:signal_app/ui/auth/auth_screen.dart';
import 'package:signal_app/ui/common/theme.dart';
import 'package:signal_app/ui/settings/terms_screen.dart';

const _terms = {
  'version': '2026-12-29',
  'effective_date': '2026-12-29',
  'articles': [
    {
      'title': '제1조 (목적)',
      'paragraphs': ['이 약관은 signal을 쓰는 데 필요한 권리와 의무를 정합니다.'],
    },
    {
      'title': '제6조 (투자 판단과 책임)',
      'paragraphs': ['지표와 알림은 앞날을 보장하지 않습니다.', '투자 결정과 그 결과는 회원 본인의 몫입니다.'],
    },
  ],
};

const _memberBody = {
  'provider': 'google',
  'subject': 'sub-a',
  'email': 'a@example.com',
  'marketing_opt_in': false,
  'processing_suspended': false,
  'age_affirmed_at': '2026-12-29T03:00:00Z',
  'china_notice_at': null,
  'policy_version': '2026-12-29',
  'created_at': '2026-12-29T03:00:00Z',
  'terms_version': '2026-12-29',
  'terms_agreed_at': '2026-12-29T03:00:00Z',
  'access': <Object>[],
  'settings': <Object>[],
};

/// 요청을 적어 두는 가짜 서버. [termsFailures]번까지는 약관 요청을 실패시킨다.
class _Server {
  _Server({this.termsFailures = 0});

  int termsFailures;
  final requests = <http.Request>[];

  http.Client get client => MockClient((request) async {
    requests.add(request);
    const json = {'content-type': 'application/json; charset=utf-8'};
    if (request.url.path == '/v1/terms') {
      if (termsFailures > 0) {
        termsFailures--;
        return http.Response('{}', 503, headers: json);
      }
      return http.Response(jsonEncode(_terms), 200, headers: json);
    }
    if (request.url.path == '/v1/accounts/signup') {
      return http.Response(jsonEncode({'token': 't1', 'member': _memberBody}), 200, headers: json);
    }
    return http.Response('{}', 404, headers: json);
  });

  AccountService get accounts => AccountService(AccountApi(client: client));

  Map<String, dynamic> get signupBody =>
      jsonDecode(requests.firstWhere((r) => r.url.path == '/v1/accounts/signup').body) as Map<String, dynamic>;
}

Future<void> _openSignup(WidgetTester tester, _Server server, {List<Member>? signedIn}) async {
  await tester.pumpWidget(
    MaterialApp(
      theme: signalTheme(),
      home: AuthScreen(
        locale: 'ko-KR',
        iphone: false,
        googleClientId: 'client-id',
        requestGoogleCode: (_) async => (code: 'code', redirectUri: 'postmessage'),
        accounts: server.accounts,
        onSignedIn: (token, member, {required firstTime}) => signedIn?.add(member),
      ),
    ),
  );
  await tester.tap(find.text('회원가입'));
  await tester.pumpAndSettle();
}

Future<void> _tapSignup(WidgetTester tester) async {
  await tester.scrollUntilVisible(find.text('구글로 가입'), 200);
  await tester.tap(find.text('구글로 가입'));
  await tester.pumpAndSettle();
}

void main() {
  group('AccountApi', () {
    test('이용약관을 서버 응답 그대로 옮긴다', () async {
      final terms = await _Server().accounts.terms();
      expect(terms.version, '2026-12-29');
      expect(terms.articles.map((a) => a.title), ['제1조 (목적)', '제6조 (투자 판단과 책임)']);
      expect(terms.articles.last.paragraphs, hasLength(2));
    });

    test('이용약관을 받지 못하면 무엇을 하면 되는지 적힌 예외다', () async {
      await expectLater(
        _Server(termsFailures: 1).accounts.terms(),
        throwsA(isA<AccountException>().having((e) => e.message, 'message', contains('잠시 뒤 다시'))),
      );
    });

    test('회원 정보에서 약관 동의 기록을 읽고, 없으면 비워 둔다', () async {
      final server = _Server();
      final session = await server.accounts.signup(
        credential: 'code',
        redirectUri: 'postmessage',
        ageAffirmed: true,
        termsAgreed: true,
        marketingOptIn: false,
        region: 'KR',
        chinaNoticeAccepted: false,
      );
      expect(session.member.termsVersion, '2026-12-29');
      expect(session.member.termsAgreedAt, '2026-12-29T03:00:00Z');
      expect(server.signupBody['terms_agreed'], isTrue);
    });
  });

  group('TermsScreen', () {
    Future<void> pump(WidgetTester tester, AccountService? accounts) async {
      await tester.pumpWidget(
        MaterialApp(
          theme: signalTheme(),
          home: TermsScreen(accounts: accounts),
        ),
      );
      await tester.pumpAndSettle();
    }

    testWidgets('버전과 조항을 차례로 보인다', (tester) async {
      await pump(tester, _Server().accounts);
      expect(find.textContaining('버전 2026-12-29'), findsOneWidget);
      expect(find.text('제1조 (목적)'), findsOneWidget);
      expect(find.text('투자 결정과 그 결과는 회원 본인의 몫입니다.'), findsOneWidget);
    });

    testWidgets('불러오지 못하면 이유와 다시 시도가 보이고, 다시 누르면 불러온다', (tester) async {
      await pump(tester, _Server(termsFailures: 1).accounts);
      expect(find.textContaining('이용약관을 불러오지 못했습니다'), findsOneWidget);
      await tester.tap(find.text('다시 시도'));
      await tester.pumpAndSettle();
      expect(find.text('제1조 (목적)'), findsOneWidget);
    });

    testWidgets('서버 연결이 없으면 그렇다고 알린다', (tester) async {
      await pump(tester, null);
      expect(find.text('서버 연결이 준비되지 않았습니다.'), findsOneWidget);
    });
  });

  group('가입 화면', () {
    testWidgets('이용약관에 동의하지 않으면 가입을 보내지 않고 이유를 알린다', (tester) async {
      final server = _Server();
      await _openSignup(tester, server);
      await tester.tap(find.text('만 14세 이상입니다.'));
      await tester.pump();
      await _tapSignup(tester);
      expect(find.text('이용약관을 읽고 동의해 주세요.'), findsOneWidget);
      expect(server.requests, isEmpty);
    });

    testWidgets('동의하면 가입 요청에 동의가 담겨 간다', (tester) async {
      final server = _Server();
      final signedIn = <Member>[];
      await _openSignup(tester, server, signedIn: signedIn);
      await tester.tap(find.text('만 14세 이상입니다.'));
      await tester.tap(find.textContaining('이용약관을 읽었고 동의합니다'));
      await tester.pump();
      await _tapSignup(tester);
      expect(server.signupBody['terms_agreed'], isTrue);
      expect(server.signupBody['age_affirmed'], isTrue);
      expect(signedIn.single.termsVersion, '2026-12-29');
    });

    testWidgets('가입 전에 이용약관을 열어 읽고 돌아온다', (tester) async {
      await _openSignup(tester, _Server());
      await tester.scrollUntilVisible(find.widgetWithText(TextButton, '이용약관'), 200);
      await tester.tap(find.widgetWithText(TextButton, '이용약관'));
      await tester.pumpAndSettle();
      expect(find.text('제6조 (투자 판단과 책임)'), findsOneWidget);
      await tester.pageBack();
      await tester.pumpAndSettle();
      // 약관 화면이 닫히고 가입 화면의 동의 칸이 그대로 남아 있다.
      expect(find.text('제6조 (투자 판단과 책임)'), findsNothing);
      expect(find.widgetWithText(TextButton, '이용약관'), findsOneWidget);
    });
  });
}
