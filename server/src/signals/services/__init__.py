"""유스케이스. 도메인을 부르고, 저장소와 바깥 출처는 services/ports.py의 모양으로만 안다.

- check_service.py: 종목을 읽고, 시세를 받아 판정하고, 켜진 조건을 알림으로 보낸다.
- account_service.py: 가입, 로그인, 열람, 정정, 처리정지, 로그아웃, 탈퇴. 커밋은 저장소의 commit으로 한다.
- schedule.py: 매일 정한 시각까지 기다렸다가 작업을 넣는다.

HTTP와 FastAPI를 모른다. 토스, 슬랙, 구글, SQLAlchemy 구현 이름을 import하지 않는다.
tests/test_check_service.py가 이 폴더의 import를 허용 목록으로 검사한다: 표준 라이브러리와
signals.core·domain·services만 (ADR-0020). 구현이 필요하면 바깥(create_app·cli·tasks)이 만들어 넘긴다.
"""
