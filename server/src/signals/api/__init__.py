"""HTTP 진입점이자 조립 지점.

app.py의 create_app이 엔진, 세션, 외부 연동 구현체(구글, 시세, 알림)를 한 번 골라 라우터에 주입한다.
테스트에서는 create_app의 identity_source, market_data, notifier 인자로 가짜 구현체를 넣는다.
lifespan에서 종목을 준비하고 매일 검사 시계를 띄운다.
deps.py는 요청마다 DB 세션을 열고 닫는다.
"""
