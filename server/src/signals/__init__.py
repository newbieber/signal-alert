"""signal 서버. 알려진 트레이더의 매매법에 사용자가 자기 수치를 넣고, 종목이 그 조건에 닿으면 알린다.

주문, 종목 추천, 수익 약속은 하지 않는다.

구조는 계층형에 저장소 패턴을 더한 것이다. 그림과 고른 이유는 docs/architecture.md, 결정 기록은 ADR-0002.
의존 방향은 바깥에서 안쪽 한 방향이다.

    cli · api  →  services  →  repositories/base.py(모양)  ←  repositories(구현)
                      ↓                                            ↓
                   domain  ←───────────────────────────────────────┘
    core는 설정과 DB 엔진이고, services와 repositories가 쓴다.
"""
