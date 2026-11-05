"""HTTP 진입점과 조립.

app.py의 create_app이 엔진, 세션, 바깥 구현(구글, 시세, 알림)을 한 번 고르고 라우터에 넘긴다.
테스트는 create_app의 identity_source, market_data, notifier 인자로 가짜를 넣는다.
lifespan에서 종목을 준비하고 매일 검사 시계를 띄운다.
deps.py는 요청마다 DB 세션을 열고 닫는다.
"""
