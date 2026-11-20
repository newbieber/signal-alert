// 회원과 로그인 세션 (서버 `/v1/accounts`의 모양을 앱 안 이름으로 바꾼 것). Flutter·http를 모른다.

/// 회원 요청이 실패했다. message는 화면에 그대로 보여 줄 한국어 문장이다.
class AccountException implements Exception {
  AccountException(this.message);

  final String message;

  @override
  String toString() => message;
}

class AccessItem {
  const AccessItem(this.action, this.at);

  final String action;
  final String at;
}

class Member {
  const Member({
    required this.provider,
    required this.subject,
    required this.email,
    required this.marketingOptIn,
    required this.processingSuspended,
    required this.ageAffirmedAt,
    required this.chinaNoticeAt,
    required this.policyVersion,
    required this.createdAt,
    required this.access,
  });

  final String provider;
  final String subject;
  final String? email;
  final bool marketingOptIn;
  final bool processingSuspended;
  final String ageAffirmedAt;
  final String? chinaNoticeAt;
  final String policyVersion;
  final String createdAt;
  final List<AccessItem> access;
}

class Session {
  const Session(this.token, this.member);

  final String token;
  final Member member;
}
