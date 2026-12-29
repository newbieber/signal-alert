import 'package:signal_app/domain/account.dart';
import 'package:signal_app/ports/account_gateway.dart';

/// 회원 유스케이스: 가입, 로그인, 내 정보 열람·정정·처리정지·로그아웃·탈퇴 (accounts-privacy.md).
///
/// 지금은 규칙 없이 포트에 넘기기만 한다. 가입 조건(나이, 약관 동의, 지역 고지) 확인은 화면이 하고 서버가 다시 막는다.
/// 화면은 이 서비스만 알고, 서버를 부르는 구현체(AccountApi)는 모른다 (ADR-0027).
class AccountService {
  AccountService(this._gateway);

  final AccountGateway _gateway;

  Future<Session> signup({
    required String credential,
    required String redirectUri,
    required bool ageAffirmed,
    required bool termsAgreed,
    required bool marketingOptIn,
    required String region,
    required bool chinaNoticeAccepted,
  }) => _gateway.signup(
    credential: credential,
    redirectUri: redirectUri,
    ageAffirmed: ageAffirmed,
    termsAgreed: termsAgreed,
    marketingOptIn: marketingOptIn,
    region: region,
    chinaNoticeAccepted: chinaNoticeAccepted,
  );

  Future<Session> login({required String credential, required String redirectUri}) =>
      _gateway.login(credential: credential, redirectUri: redirectUri);

  Future<TermsDocument> terms() => _gateway.terms();

  Future<Member> view(String token) => _gateway.view(token);

  Future<Member> correctMarketing(String token, bool marketingOptIn) =>
      _gateway.correctMarketing(token, marketingOptIn);

  Future<Member> setSuspended(String token, bool suspended) => _gateway.setSuspended(token, suspended);

  Future<void> logout(String token) => _gateway.logout(token);

  Future<void> withdraw(String token) => _gateway.withdraw(token);
}
