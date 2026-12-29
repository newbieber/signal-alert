import 'package:signal_app/domain/support.dart';
import 'package:signal_app/ports/contact_opener.dart';
import 'package:signal_app/ports/support_gateway.dart';

/// 공지, 자주 묻는 질문, 문의 유스케이스 (ADR-0038).
///
/// 문의 메일에는 앱 버전과 플랫폼을 미리 적어 둔다. 무엇을 쓰는지 되묻는 일을 줄이려는 것이다.
/// 회원 번호, 이메일, 기기 ID는 넣지 않는다. 보낼지와 무엇을 더 적을지는 사용자가 메일 앱에서 정한다.
class SupportService {
  SupportService(this._gateway, this._contact, {required this.appVersion, required this.platform});

  final SupportGateway _gateway;
  final ContactOpener _contact;
  final String appVersion;

  /// `android`, `ios`, 또는 빈 문자열.
  final String platform;

  Future<SupportPage> load() async {
    // 둘을 같이 부른다. 하나가 실패하면 그 예외(SupportException)가 그대로 나가 화면이 이유를 보여 준다.
    final notices = _gateway.notices();
    final info = _gateway.info();
    await Future.wait([notices, info]);
    return SupportPage(notices: await notices, info: await info);
  }

  String get inquiryBody {
    final where = platform.isEmpty ? '' : ' ($platform)';
    return '\n\n\n---\n아래는 문제를 찾는 데 쓰는 정보입니다. 지워도 됩니다.\nsignal $appVersion$where';
  }

  Future<bool> inquire(String address) => _contact.compose(address: address, subject: 'signal 문의', body: inquiryBody);
}
