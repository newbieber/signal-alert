"""DB 저장소. Repository 패턴을 쓰므로 services는 services/ports.py의 StockRepository·AlertRequestRepository·AccountRepository 인터페이스만 안다.

tables.py에는 SQLAlchemy 테이블을 도메인 모델과 분리해 두고, 저장소가 행을 도메인 모델로 바꿔 돌려준다.
"""
