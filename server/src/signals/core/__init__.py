"""설정 계층. 환경 변수와 DB 엔진을 맡는다.

config.py는 .env를 Pydantic Settings로 읽고 상대 경로를 프로젝트 루트 기준으로 바꾼다.
database.py에는 SQLAlchemy 비동기 엔진과 세션 팩토리, 테이블의 Base가 있다. 테이블 정의는 adapters/db/tables.py에 있다.
다른 계층은 import하지 않는다.
"""
