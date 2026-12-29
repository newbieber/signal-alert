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

/// 열람에 보이는 내 수치 한 묶음 (서버 `settings`). 저장한 그대로이고 기본값은 없다.
/// 이름과 보일 값(text)은 서버가 매매법 선언에서 만들어 준다. 앱은 따로 들고 있지 않는다.
class SavedSetting {
  const SavedSetting({
    required this.scope,
    required this.name,
    required this.overrides,
    required this.hasConditions,
    required this.alerts,
    required this.updatedAt,
  });

  final String scope;
  final String name;
  final List<SavedValue> overrides;
  final bool hasConditions; // 알림 받을 조건이 있는 범위인가 (계좌 값은 없다)
  final List<String>? alerts; // 조건 이름. null이면 모든 조건
  final String updatedAt;
}

class SavedValue {
  const SavedValue(this.name, this.text);

  final String name;
  final String text;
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
    this.settings = const [],
    this.termsVersion,
    this.termsAgreedAt,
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
  final List<SavedSetting> settings;

  /// 가입할 때 동의한 이용약관의 버전과 그 시각 (ADR-0041). 약관이 생기기 전에 가입했으면 비어 있다.
  final String? termsVersion;
  final String? termsAgreedAt;
}

/// 이용약관 본문 (서버 `GET /v1/terms`).
class TermsDocument {
  const TermsDocument({required this.version, required this.articles});

  final String version;
  final List<TermsArticle> articles;
}

class TermsArticle {
  const TermsArticle(this.title, this.paragraphs);

  final String title;
  final List<String> paragraphs;
}

class Session {
  const Session(this.token, this.member);

  final String token;
  final Member member;
}
