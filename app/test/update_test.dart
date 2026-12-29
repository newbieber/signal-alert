import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:signal_app/adapters/http/update_api.dart';
import 'package:signal_app/adapters/platform/store_launcher.dart';
import 'package:signal_app/app/version.dart';
import 'package:signal_app/domain/app_update.dart';
import 'package:signal_app/ports/store_opener.dart';
import 'package:signal_app/ports/update_gateway.dart';
import 'package:signal_app/services/update_service.dart';
import 'package:signal_app/ui/common/theme.dart';
import 'package:signal_app/ui/update/update_gate.dart';

class _FakeGateway implements UpdateGateway {
  _FakeGateway(this.answer);

  final Future<UpdateAdvice> Function() answer;
  final asked = <String>[];

  @override
  Future<UpdateAdvice> check({required String platform, required String current}) {
    asked.add('$platform $current');
    return answer();
  }
}

class _FakeStore implements StoreOpener {
  _FakeStore({this.opens = true});

  final bool opens;
  final opened = <String>[];

  @override
  Future<bool> open(String url) async {
    opened.add(url);
    return opens;
  }
}

UpdateService _service(
  Future<UpdateAdvice> Function() answer, {
  _FakeStore? store,
  String platform = 'android',
  Duration timeout = const Duration(seconds: 3),
}) =>
    UpdateService(_FakeGateway(answer), store ?? _FakeStore(), platform: platform, current: '1.0.0', timeout: timeout);

Future<void> _pump(WidgetTester tester, UpdateService updates) => tester.pumpWidget(
  MaterialApp(
    theme: signalTheme(),
    home: const Scaffold(body: Text('홈')),
    builder: (context, child) => UpdateGate(updates: updates, child: child!),
  ),
);

UpdateApi _api(String body, {int status = 200}) => UpdateApi(
  client: MockClient(
    (request) async =>
        http.Response(body, status, headers: {'content-type': 'application/json; charset=utf-8'}, request: request),
  ),
);

void main() {
  test('앱 버전 상수는 pubspec.yaml의 version과 같다', () {
    final line = File('pubspec.yaml').readAsLinesSync().firstWhere((l) => l.startsWith('version:'));
    expect(appVersion, line.split(':')[1].trim().split('+').first);
  });

  group('UpdateService', () {
    test('서버가 실패해도 막지 않는다', () async {
      final advice = await _service(() async => throw const UpdateCheckException('끊김')).check();
      expect(advice.kind, UpdateKind.none);
    });

    test('서버가 정한 시간 안에 답하지 않으면 막지 않고 넘어간다', () async {
      final never = Completer<UpdateAdvice>();
      final advice = await _service(() => never.future, timeout: const Duration(milliseconds: 10)).check();
      expect(advice.kind, UpdateKind.none);
    });

    test('안드로이드·iOS가 아니면 서버에 묻지 않는다', () async {
      final gateway = _FakeGateway(() async => const UpdateAdvice(UpdateKind.required));
      final service = UpdateService(gateway, _FakeStore(), platform: '', current: '1.0.0');
      expect((await service.check()).kind, UpdateKind.none);
      expect(gateway.asked, isEmpty);
    });

    test('플랫폼과 지금 버전을 보낸다', () async {
      final gateway = _FakeGateway(() async => UpdateAdvice.none);
      await UpdateService(gateway, _FakeStore(), platform: 'ios', current: '1.2.3').check();
      expect(gateway.asked, ['ios 1.2.3']);
    });
  });

  group('UpdateApi', () {
    test('서버의 판정과 스토어 주소를 그대로 옮긴다', () async {
      final api = _api(jsonEncode({'update': 'required', 'store_url': 'https://play.example/signal'}));
      final advice = await api.check(platform: 'android', current: '1.0.0');
      expect(advice.kind, UpdateKind.required);
      expect(advice.storeUrl, 'https://play.example/signal');
    });

    test('모르는 판정 값이 오면 막지 않는다', () async {
      final advice = await _api(jsonEncode({'update': 'someday', 'store_url': ''}))
          .check(platform: 'android', current: '1.0.0');
      expect(advice.kind, UpdateKind.none);
    });

    test('200이 아니거나 형식이 다르면 예외다', () async {
      expect(
        () => _api('{}', status: 500).check(platform: 'ios', current: '1.0.0'),
        throwsA(isA<UpdateCheckException>()),
      );
      expect(() => _api('[]').check(platform: 'ios', current: '1.0.0'), throwsA(isA<UpdateCheckException>()));
    });

    test('요청 주소에 플랫폼과 버전이 들어간다', () async {
      late Uri seen;
      final api = UpdateApi(
        base: 'https://api.example',
        client: MockClient((request) async {
          seen = request.url;
          return http.Response(jsonEncode({'update': 'none', 'store_url': ''}), 200);
        }),
      );
      await api.check(platform: 'ios', current: '1.2.3');
      expect(seen.toString(), 'https://api.example/v1/app-versions/ios?current=1.2.3');
    });
  });

  test('스토어 주소는 https만 연다', () async {
    expect(await const StoreLauncher().open('javascript:alert(1)'), isFalse);
    expect(await const StoreLauncher().open('http://play.example/signal'), isFalse);
    expect(await const StoreLauncher().open(''), isFalse);
  });

  group('UpdateGate', () {
    testWidgets('업데이트가 필요 없으면 화면을 그대로 보인다', (tester) async {
      await _pump(tester, _service(() async => UpdateAdvice.none));
      await tester.pumpAndSettle();
      expect(find.text('홈'), findsOneWidget);
      expect(find.text('업데이트가 필요합니다'), findsNothing);
      expect(find.text('새 버전이 나왔습니다.'), findsNothing);
    });

    testWidgets('꼭 올려야 하면 안내만 보이고, 뒤 화면은 읽어 주지 않으며, 버튼이 스토어를 연다', (tester) async {
      final semantics = tester.ensureSemantics();
      final store = _FakeStore();
      await _pump(
        tester,
        _service(
          () async => const UpdateAdvice(UpdateKind.required, storeUrl: 'https://play.example/signal'),
          store: store,
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('업데이트가 필요합니다'), findsOneWidget);
      expect(find.text('나중에'), findsNothing);
      expect(find.semantics.byLabel('홈'), findsNothing);
      expect(find.semantics.byLabel(RegExp('업데이트가 필요합니다')), findsWidgets);

      await tester.tap(find.text('업데이트'));
      await tester.pumpAndSettle();
      expect(store.opened, ['https://play.example/signal']);
      semantics.dispose();
    });

    testWidgets('스토어를 열지 못하면 직접 찾으라고 알린다', (tester) async {
      await _pump(
        tester,
        _service(
          () async => const UpdateAdvice(UpdateKind.required, storeUrl: 'https://play.example/signal'),
          store: _FakeStore(opens: false),
        ),
      );
      await tester.pumpAndSettle();
      await tester.tap(find.text('업데이트'));
      await tester.pumpAndSettle();
      expect(find.textContaining('스토어를 열지 못했습니다'), findsOneWidget);
    });

    testWidgets('스토어 주소가 없으면 버튼 없이 안내만 보인다', (tester) async {
      await _pump(tester, _service(() async => const UpdateAdvice(UpdateKind.required)));
      await tester.pumpAndSettle();
      expect(find.text('업데이트가 필요합니다'), findsOneWidget);
      expect(find.text('업데이트'), findsNothing);
    });

    testWidgets('올리면 좋은 정도면 화면 위에 띠를 얹고, 나중에를 누르면 사라진다', (tester) async {
      await _pump(
        tester,
        _service(() async => const UpdateAdvice(UpdateKind.recommended, storeUrl: 'https://play.example/signal')),
      );
      await tester.pumpAndSettle();
      expect(find.text('홈'), findsOneWidget);
      expect(find.text('새 버전이 나왔습니다.'), findsOneWidget);

      await tester.tap(find.text('나중에'));
      await tester.pumpAndSettle();
      expect(find.text('새 버전이 나왔습니다.'), findsNothing);
      expect(find.text('홈'), findsOneWidget);
    });

    testWidgets('서버가 답하기 전에도 화면은 바로 보인다', (tester) async {
      final later = Completer<UpdateAdvice>();
      await _pump(tester, _service(() => later.future));
      await tester.pump();
      expect(find.text('홈'), findsOneWidget);
      later.complete(UpdateAdvice.none);
      await tester.pumpAndSettle();
    });
  });
}
