import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:signal_app/adapters/http/support_api.dart';
import 'package:signal_app/adapters/platform/mail_launcher.dart';
import 'package:signal_app/domain/support.dart';
import 'package:signal_app/ports/contact_opener.dart';
import 'package:signal_app/ports/support_gateway.dart';
import 'package:signal_app/services/support_service.dart';
import 'package:signal_app/ui/common/theme.dart';
import 'package:signal_app/ui/support/support_screen.dart';

class _FakeGateway implements SupportGateway {
  _FakeGateway({this.noticeList = const [], this.contact = 'help@signal.example', this.failures = 0});

  final List<Notice> noticeList;
  final String contact;

  /// 앞에서부터 이 횟수만큼은 실패한다. "다시 시도"를 확인하려고 둔다.
  int failures;

  @override
  Future<List<Notice>> notices() async {
    if (failures > 0) {
      failures--;
      throw const SupportException('서버에 연결하지 못했습니다. 잠시 뒤 다시 열어 주세요.');
    }
    return noticeList;
  }

  @override
  Future<SupportInfo> info() async => SupportInfo(
    contact: contact,
    faqs: const [Faq('종목을 추천해 주나요', '아니요. 종목, 매매법, 수치를 모두 직접 고릅니다.'), Faq('주문도 할 수 있나요', '아니요.')],
  );
}

class _FakeMail implements ContactOpener {
  _FakeMail({this.opens = true});

  final bool opens;
  final sent = <String>[];

  @override
  Future<bool> compose({required String address, required String subject, required String body}) async {
    sent.add('$address|$subject|$body');
    return opens;
  }
}

SupportService _service(_FakeGateway gateway, {_FakeMail? mail}) =>
    SupportService(gateway, mail ?? _FakeMail(), appVersion: '1.2.3', platform: 'android');

Future<void> _pump(WidgetTester tester, SupportService supports) async {
  await tester.pumpWidget(
    MaterialApp(
      theme: signalTheme(),
      home: SupportScreen(supports: supports),
    ),
  );
  await tester.pumpAndSettle();
}

SupportApi _api(Map<String, String> bodies, {int status = 200}) => SupportApi(
  client: MockClient(
    (request) async => http.Response(
      bodies[request.url.path] ?? '{}',
      status,
      headers: {'content-type': 'application/json; charset=utf-8'},
    ),
  ),
);

void main() {
  group('SupportApi', () {
    test('공지와 도움말을 서버 응답 그대로 옮기고 시각은 UTC로 읽는다', () async {
      final api = _api({
        '/v1/notices': jsonEncode({
          'notices': [
            {'id': 3, 'title': '점검 안내', 'body': '두 시간 쉽니다.', 'starts_at': '2026-12-29T03:00:00Z', 'ends_at': null},
          ],
        }),
        '/v1/support': jsonEncode({
          'contact': 'help@signal.example',
          'faqs': [
            {'question': '질문', 'answer': '답'},
          ],
        }),
      });
      final notice = (await api.notices()).single;
      expect((notice.id, notice.title, notice.body), (3, '점검 안내', '두 시간 쉽니다.'));
      expect(notice.startsAt, DateTime.utc(2026, 12, 29, 3));
      final info = await api.info();
      expect(info.contact, 'help@signal.example');
      expect(info.faqs.single.question, '질문');
    });

    test('200이 아니거나 형식이 다르면 무엇을 하면 되는지 적힌 예외다', () async {
      await expectLater(
        _api({}, status: 503).notices(),
        throwsA(isA<SupportException>().having((e) => e.message, 'message', contains('잠시 뒤 다시'))),
      );
      await expectLater(_api({'/v1/notices': '{"notices": 1}'}).notices(), throwsA(isA<SupportException>()));
      await expectLater(_api({'/v1/support': '{}'}).info(), throwsA(isA<SupportException>()));
    });
  });

  group('MailLauncher', () {
    test('메일 주소에 제목과 본문을 채우고 빈칸을 +로 바꾸지 않는다', () {
      final uri = MailLauncher.mailUri(address: 'help@signal.example', subject: 'signal 문의', body: '첫 줄\n둘째 줄')!;
      expect(uri.scheme, 'mailto');
      expect(uri.path, 'help@signal.example');
      expect(uri.toString(), isNot(contains('+')));
      expect(uri.queryParameters['subject'], 'signal 문의');
      expect(uri.queryParameters['body'], '첫 줄\n둘째 줄');
    });

    test('메일 주소 모양이 아니면 열지 않는다', () async {
      for (final address in ['', 'help', 'https://signal.example', 'a@b.c?cc=x@y.z', 'a@b.c,x@y.z', 'a b@c.d']) {
        expect(
          MailLauncher.mailUri(address: address, subject: '', body: ''),
          isNull,
          reason: address,
        );
      }
      expect(await const MailLauncher().compose(address: 'help', subject: '', body: ''), isFalse);
    });
  });

  test('문의 메일에는 앱 버전과 플랫폼만 미리 적힌다', () async {
    final mail = _FakeMail();
    final service = _service(_FakeGateway(), mail: mail);
    await service.inquire('help@signal.example');
    expect(mail.sent.single, startsWith('help@signal.example|signal 문의|'));
    expect(service.inquiryBody, contains('signal 1.2.3 (android)'));
    expect(service.inquiryBody, contains('지워도 됩니다'));
  });

  group('SupportScreen', () {
    testWidgets('공지, 자주 묻는 질문, 문의하기가 한 화면에 보인다', (tester) async {
      final gateway = _FakeGateway(
        noticeList: [Notice(id: 1, title: '점검 안내', body: '두 시간 쉽니다.', startsAt: DateTime(2026, 12, 29, 12).toUtc())],
      );
      await _pump(tester, _service(gateway));
      expect(find.text('점검 안내'), findsOneWidget);
      expect(find.text('2026년 12월 29일'), findsOneWidget);
      expect(find.text('두 시간 쉽니다.'), findsOneWidget);
      expect(find.text('종목을 추천해 주나요'), findsOneWidget);
      expect(find.text('문의하기'), findsOneWidget);
    });

    testWidgets('질문을 누르면 답이 펼쳐진다', (tester) async {
      await _pump(tester, _service(_FakeGateway()));
      expect(find.text('아니요. 종목, 매매법, 수치를 모두 직접 고릅니다.'), findsNothing);
      await tester.tap(find.text('종목을 추천해 주나요'));
      await tester.pumpAndSettle();
      expect(find.text('아니요. 종목, 매매법, 수치를 모두 직접 고릅니다.'), findsOneWidget);
    });

    testWidgets('공지가 없으면 없다고 알린다', (tester) async {
      await _pump(tester, _service(_FakeGateway()));
      expect(find.text('지금 올라온 공지가 없습니다.'), findsOneWidget);
    });

    testWidgets('문의하기는 서버가 준 주소로 메일을 열고, 못 열면 주소를 알려 준다', (tester) async {
      final mail = _FakeMail(opens: false);
      await _pump(tester, _service(_FakeGateway(), mail: mail));
      await tester.scrollUntilVisible(find.text('문의하기'), 200);
      await tester.tap(find.text('문의하기'));
      await tester.pumpAndSettle();
      expect(mail.sent.single, startsWith('help@signal.example|'));
      expect(find.textContaining('help@signal.example 로 메일을 보내 주세요'), findsOneWidget);
    });

    testWidgets('문의 주소가 없으면 버튼을 보이지 않는다', (tester) async {
      await _pump(tester, _service(_FakeGateway(contact: '')));
      expect(find.text('문의하기'), findsNothing);
      expect(find.text('문의 주소가 아직 정해지지 않았습니다.'), findsOneWidget);
    });

    testWidgets('불러오지 못하면 이유와 다시 시도가 보이고, 다시 누르면 불러온다', (tester) async {
      await _pump(tester, _service(_FakeGateway(failures: 1)));
      expect(find.textContaining('서버에 연결하지 못했습니다'), findsOneWidget);
      await tester.tap(find.text('다시 시도'));
      await tester.pumpAndSettle();
      expect(find.text('자주 묻는 질문'), findsOneWidget);
    });
  });
}
