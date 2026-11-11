"""도메인 계층. 봉, 지표, 매매법 판정, 회원 규칙을 순수 파이썬으로 담는다.

FastAPI, SQLAlchemy, httpx를 import하지 않으므로 네트워크와 DB 없이 테스트할 수 있다.
모델은 frozen dataclass로 만들고, 도메인 예외는 하위 패키지마다 따로 둔다 (accounts.membership.AccountError).
HTTP 상태 코드는 여기서 정하지 않고, api/v1이 예외를 상태 코드로 바꾼다.

- accounts: 회원 가입·로그인 규칙, 처리방침, 로그인 버튼 순서.
- checking: 일봉, 지표, 매매법 그룹과 판정.
"""
