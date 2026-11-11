"""유스케이스 계층. 도메인을 호출하고, 저장소와 외부 시스템은 services/ports.py의 포트(인터페이스)로만 다룬다.

- check_service.py: 종목을 읽고, 시세를 받아 판정하고, 켜진 조건을 알림으로 보낸다.
- account_service.py: 가입, 로그인, 열람, 정정, 처리정지, 로그아웃, 탈퇴. 커밋은 저장소의 commit으로 한다.
- schedule.py: 매일 정한 시각까지 기다렸다가 작업을 넣는다.

HTTP와 FastAPI에 의존하지 않고, 토스·슬랙·구글·SQLAlchemy 구현체도 import하지 않는다.
tests/test_check_service.py가 이 폴더의 import를 허용 목록으로 검사하며, 허용하는 것은 표준 라이브러리와
signals.core·domain·services뿐이다 (ADR-0020). 구현체는 조립 지점(create_app·cli·tasks)에서 만들어 의존성 주입으로 받는다.
"""
