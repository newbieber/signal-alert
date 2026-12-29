import 'package:signal_app/ports/store_opener.dart';
import 'package:url_launcher/url_launcher.dart';

/// 스토어 주소를 기기의 스토어 앱이나 브라우저로 연다 (StoreOpener).
class StoreLauncher implements StoreOpener {
  const StoreLauncher();

  @override
  Future<bool> open(String url) async {
    final uri = Uri.tryParse(url);
    // 서버 설정이 잘못돼도 앱이 엉뚱한 종류의 주소를 열지 않게 https만 받는다.
    if (uri == null || uri.scheme != 'https') return false;
    try {
      return await launchUrl(uri, mode: LaunchMode.externalApplication);
    } catch (error) {
      return false;
    }
  }
}
