/// 문의 메일을 쓰는 화면을 연다. 구현체는 adapters/platform/mail_launcher.dart.
abstract interface class ContactOpener {
  /// 받는 사람 [address], 제목 [subject], 본문 [body]를 채워 메일 앱을 연다. 열었으면 true.
  Future<bool> compose({required String address, required String subject, required String body});
}
