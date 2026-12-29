import 'package:signal_app/ports/contact_opener.dart';
import 'package:url_launcher/url_launcher.dart';

/// 기기의 메일 앱으로 문의 메일을 쓴다 (ContactOpener).
class MailLauncher implements ContactOpener {
  const MailLauncher();

  /// 서버가 준 주소가 메일 주소 모양일 때만 연다. 주소 자리에 다른 것이 끼어들지 않게 한다.
  static final _address = RegExp(r'^[^\s@?&,;:<>]+@[^\s@?&,;:<>]+\.[^\s@?&,;:<>]+$');

  static Uri? mailUri({required String address, required String subject, required String body}) {
    if (!_address.hasMatch(address)) return null;
    // Uri의 queryParameters는 빈칸을 +로 바꿔서 메일 앱에 +가 그대로 보인다. 직접 %20으로 만든다.
    final query = 'subject=${Uri.encodeComponent(subject)}&body=${Uri.encodeComponent(body)}';
    return Uri.parse('mailto:$address?$query');
  }

  @override
  Future<bool> compose({required String address, required String subject, required String body}) async {
    final uri = mailUri(address: address, subject: subject, body: body);
    if (uri == null) return false;
    try {
      return await launchUrl(uri);
    } catch (error) {
      return false;
    }
  }
}
