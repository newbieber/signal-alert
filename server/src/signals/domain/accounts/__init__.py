"""회원 도메인. 소셜 계정으로만 가입·로그인하며 비밀번호는 저장하지 않는다.

수집, 동의, 열람, 정정, 삭제, 처리정지는 accounts-privacy.md의 조건을 따른다.

- membership.py: Member, VerifiedIdentity, 가입·로그인 규칙(assert_can_*), 오류 문장과 AccountError 계열.
- policy.py: 처리방침 문장. GET /v1/privacy가 그대로 내보낸다.
- login_providers.py: 기기 지역에 따른 로그인 버튼 순서.

공급자에게 인증 코드를 확인받는 일은 여기서 하지 않는다. 그 인터페이스는 services/ports.py의 IdentitySource 포트에 있다.
"""
