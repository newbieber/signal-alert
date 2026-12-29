import 'package:signal_app/domain/account.dart';

/// 회원 가입·로그인·내 정보 (서버 `/v1/accounts`). 구현체는 adapters/http/account_api.dart.
/// 실패하면 AccountException을 던진다.
abstract interface class AccountGateway {
  Future<Session> signup({
    required String credential,
    required String redirectUri,
    required bool ageAffirmed,
    required bool termsAgreed,
    required bool marketingOptIn,
    required String region,
    required bool chinaNoticeAccepted,
  });

  Future<Session> login({required String credential, required String redirectUri});

  /// 이용약관 본문. 로그인 없이 부른다 (ADR-0041).
  Future<TermsDocument> terms();

  Future<Member> view(String token);

  Future<Member> correctMarketing(String token, bool marketingOptIn);

  Future<Member> setSuspended(String token, bool suspended);

  Future<void> logout(String token);

  Future<void> withdraw(String token);
}
