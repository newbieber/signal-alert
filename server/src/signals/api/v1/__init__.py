"""v1 HTTP 경로. 요청·응답 형식을 정하고, 도메인 예외를 상태 코드로 바꾼다.

- accounts.py: /v1/accounts/*, /v1/privacy.
- schemas.py: Pydantic 요청·응답. 도메인 객체를 그대로 내보내지 않는다. 받지 않는 칸이 오면 422.

일은 services에 맡긴다. 여기서는 저장소를 직접 만들어 서비스에 넣는 것까지만 한다.
"""
