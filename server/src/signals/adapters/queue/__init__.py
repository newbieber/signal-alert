"""알림 큐 어댑터. services/ports.py의 AlertPublisher·AlertQueue 포트를 구현한다 (ADR-0019).

지금은 Kafka 하나다. AWS로 올릴 때(9주차) SQS로 바꾸면 이 폴더에 구현체를 더하고 cli의 조립만 바꾼다.
"""
