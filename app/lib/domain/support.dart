/// 공지 (서버 `GET /v1/notices`, ADR-0038). 서버가 지금 보일 것만 골라 준다.
class Notice {
  const Notice({required this.id, required this.title, required this.body, required this.startsAt});

  final int id;
  final String title;
  final String body;

  /// 공지가 올라온 순간 (UTC). 화면에 보일 때 기기 시간대의 날짜로 바꾼다.
  final DateTime startsAt;
}

class Faq {
  const Faq(this.question, this.answer);

  final String question;
  final String answer;
}

/// 자주 묻는 질문과 문의할 곳 (서버 `GET /v1/support`).
class SupportInfo {
  const SupportInfo({required this.contact, required this.faqs});

  /// 문의 메일 주소. 비어 있으면 [문의하기]를 보이지 않는다.
  final String contact;
  final List<Faq> faqs;
}

/// 공지와 도움말 화면에 한 번에 보이는 것.
class SupportPage {
  const SupportPage({required this.notices, required this.info});

  final List<Notice> notices;
  final SupportInfo info;
}

class SupportException implements Exception {
  const SupportException(this.message);

  final String message;
}
