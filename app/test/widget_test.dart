import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:signal_app/auth_screen.dart';
import 'package:signal_app/login_providers.dart';

void main() {
  test('한국은 구글이 카카오보다 앞이다', () {
    final buttons = loginProviders('ko-KR');
    expect(buttons.first, 'google');
    expect(buttons.indexOf('kakao'), greaterThan(buttons.indexOf('apple')));
    expect(buttonLabel('line', '로그인'), '라인으로 로그인');
    expect(buttonLabel('google', '가입'), '구글로 가입');
  });

  test('중국은 위챗이 앞이다', () {
    expect(loginProviders('zh-CN'), ['wechat', 'apple']);
  });

  testWidgets('로그인 화면에 비밀번호 칸이 없다', (WidgetTester tester) async {
    await tester.pumpWidget(
      const MaterialApp(home: AuthScreen(locale: 'ko-KR', iphone: false)),
    );
    expect(find.text('로그인'), findsOneWidget);
    expect(find.byType(TextField), findsNothing);
    expect(find.text('구글로 로그인'), findsOneWidget);
    expect(find.text('네이버로 로그인'), findsOneWidget);
  });

  testWidgets('회원가입으로 넘어가면 가입 버튼이 보인다', (WidgetTester tester) async {
    await tester.pumpWidget(
      const MaterialApp(home: AuthScreen(locale: 'ko-KR', iphone: false)),
    );
    await tester.tap(find.text('회원가입'));
    await tester.pump();
    expect(find.text('회원가입'), findsOneWidget);
    expect(find.text('카카오로 가입'), findsOneWidget);
    expect(find.byType(TextField), findsNothing);
  });

  testWidgets('가입 전에 처리방침을 연다', (WidgetTester tester) async {
    await tester.pumpWidget(
      const MaterialApp(home: AuthScreen(locale: 'ko-KR', iphone: false)),
    );
    await tester.tap(find.text('개인정보 처리방침'));
    await tester.pumpAndSettle();
    expect(find.text('수집 항목과 목적'), findsOneWidget);
    await tester.scrollUntilVisible(find.textContaining('로그인한 화면에서'), 400);
    expect(find.textContaining('로그인한 화면에서'), findsOneWidget);
  });

  testWidgets('회원가입은 홍보 거절을 막지 않는다고 적는다', (WidgetTester tester) async {
    await tester.pumpWidget(
      const MaterialApp(home: AuthScreen(locale: 'ko-KR', iphone: false)),
    );
    await tester.tap(find.text('회원가입'));
    await tester.pump();
    expect(find.text('만 14세 이상입니다.'), findsOneWidget);
    expect(find.textContaining('거절해도 가입할 수 있습니다'), findsOneWidget);
    expect(find.byType(TextField), findsNothing);
  });

  testWidgets('중국 화면은 처리 전 고지를 보여 준다', (WidgetTester tester) async {
    await tester.pumpWidget(
      const MaterialApp(home: AuthScreen(locale: 'zh-CN', iphone: false)),
    );
    expect(find.textContaining('처리 전 고지'), findsOneWidget);
    expect(find.text('위챗으로 로그인'), findsOneWidget);
  });
}
