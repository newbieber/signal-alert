"""DB 저장소. Repository 패턴: services는 services/ports.py의 SymbolRepository·AccountRepository 모양으로만 안다.

tables.py는 SQLAlchemy 테이블이다. 도메인 모델과 분리하고, 저장소가 행을 도메인 모델로 바꿔 돌려준다.
"""
