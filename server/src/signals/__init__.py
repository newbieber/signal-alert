"""signal 서버. 알려진 트레이더의 매매법에 사용자가 자기 수치를 넣고, 종목이 그 조건에 닿으면 알린다.

주문, 종목 추천, 수익 약속은 하지 않는다.

구조는 계층형 아키텍처에 포트·어댑터를 더했다. 구조 그림과 선택 이유는 docs/architecture.md에, 결정 기록은 ADR-0002·0020에 있다.
의존성은 바깥 계층(cli·api)에서 안쪽(domain)으로 한 방향으로만 흐른다.

    cli · api  →  services  →  services/ports.py(포트)  ←  adapters(어댑터: db, market_data, identity, notify)
                      ↓                                        ↓
                   domain  ←───────────────────────────────────┘
    core는 설정과 DB 엔진을 맡고 services와 adapters가 가져다 쓴다. 구현체는 조립 지점인 cli·api(create_app)·tasks가 골라 주입한다.
"""
