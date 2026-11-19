"""Kafka로 알림 번호를 넣고 읽는 구현체 (confluent-kafka, agent-lab과 같은 클라이언트).

confluent-kafka는 동기 라이브러리라 기다리는 호출(flush, poll, commit)은 asyncio.to_thread로 돌린다.

- 토픽은 `signal.alerts` 하나, 파티션 하나. 지금은 순서가 한 줄로 서고, 소비자는 하나만 일한다.
  소비자를 늘리려면 파티션을 늘리고 메시지 키(예: 회원 번호)를 정해야 한다.
- 넣는 쪽: acks=all, enable.idempotence=True. 브로커가 받았다고 답할 때까지 기다린 뒤에만 published_at을 적는다.
  idempotence는 클라이언트가 재시도하다 같은 메시지를 두 번 넣는 것을 막는다. 릴레이가 다시 넣는 것은 못 막으므로
  그 경우는 소비자가 sent_at으로 막는다.
- 읽는 쪽: enable.auto.commit=False. 오프셋은 sent_at을 적은 뒤 ack에서 직접 커밋한다.
  처음 붙는 소비자 그룹은 earliest부터 읽는다. 소비자가 꺼져 있던 사이에 쌓인 알림을 빠뜨리지 않으려는 것이다.
"""

import asyncio

from confluent_kafka import Consumer, KafkaError, KafkaException, Producer
from confluent_kafka.admin import AdminClient, NewTopic

from signals.services.ports import QueuedMessage, QueueError

ALERTS_TOPIC = "signal.alerts"
CONSUMER_GROUP = "signal-alert-sender"
# 브로커 답을 기다리는 최대 초. 넘으면 QueueError로 보고 릴레이는 다음 실행에 다시 넣는다.
TIMEOUT_SECONDS = 10.0


def _client_config(bootstrap: str) -> dict:
    """세 클라이언트(관리·넣기·읽기)가 같이 쓰는 설정.

    librdkafka는 재접속을 시도할 때마다 오류 줄을 찍는다(Kafka가 꺼져 있으면 10초에 100줄 넘게).
    실패는 KafkaQueueError로 올려 우리 문장으로 알리므로 클라이언트 자체 로그는 치명적인 것(2)만 남긴다.
    """
    return {"bootstrap.servers": bootstrap, "log_level": 2}


class KafkaQueueError(QueueError):
    pass


def ensure_topic(bootstrap: str, topic: str = ALERTS_TOPIC) -> None:
    """토픽이 없으면 만든다. 브로커의 자동 생성은 꺼 두었다(compose.yaml). 닿지 않으면 KafkaQueueError."""
    admin = AdminClient(_client_config(bootstrap))
    futures = admin.create_topics(
        [NewTopic(topic, num_partitions=1, replication_factor=1)], request_timeout=TIMEOUT_SECONDS
    )
    try:
        futures[topic].result(timeout=TIMEOUT_SECONDS + 5)
    except KafkaException as error:
        if error.args[0].code() == KafkaError.TOPIC_ALREADY_EXISTS:
            return
        raise KafkaQueueError(f"Kafka({bootstrap}) 토픽 준비 실패: {error}") from None
    except TimeoutError:
        raise KafkaQueueError(f"Kafka({bootstrap})에 닿지 않습니다") from None


class KafkaAlertPublisher:
    """AlertPublisher 구현체."""

    def __init__(self, bootstrap: str, topic: str = ALERTS_TOPIC) -> None:
        self._topic = topic
        self._producer = Producer(
            {
                **_client_config(bootstrap),
                "acks": "all",
                "enable.idempotence": True,
                "message.timeout.ms": int(TIMEOUT_SECONDS * 1000),
            }
        )

    async def publish(self, message: bytes) -> None:
        await asyncio.to_thread(self._produce_and_wait, message)

    def _produce_and_wait(self, message: bytes) -> None:
        result: dict[str, KafkaError | None] = {}

        def delivered(error: KafkaError | None, _message) -> None:
            result["error"] = error

        try:
            self._producer.produce(self._topic, value=message, on_delivery=delivered)
        except (KafkaException, BufferError) as error:
            raise KafkaQueueError(f"Kafka에 넣지 못함: {error}") from None
        # message.timeout.ms가 지나면 delivered가 오류와 함께 불린다. flush는 그보다 조금 더 기다린다.
        self._producer.flush(TIMEOUT_SECONDS + 5)
        if "error" not in result:
            raise KafkaQueueError("Kafka가 시간 안에 답하지 않음")
        if result["error"] is not None:
            raise KafkaQueueError(f"Kafka가 거절함: {result['error']}")

    def close(self) -> None:
        self._producer.flush(TIMEOUT_SECONDS)


class KafkaAlertQueue:
    """AlertQueue 구현체. 소비자 그룹 하나로 토픽을 읽는다."""

    def __init__(
        self, bootstrap: str, topic: str = ALERTS_TOPIC, group: str = CONSUMER_GROUP, poll_seconds: float = 1.0
    ) -> None:
        self._poll_seconds = poll_seconds
        self._consumer = Consumer(
            {
                **_client_config(bootstrap),
                "group.id": group,
                "enable.auto.commit": False,
                "auto.offset.reset": "earliest",
            }
        )
        self._consumer.subscribe([topic])

    async def receive(self) -> QueuedMessage | None:
        message = await asyncio.to_thread(self._consumer.poll, self._poll_seconds)
        if message is None:
            return None
        error = message.error()
        if error is not None:
            if error.code() == KafkaError._PARTITION_EOF:
                return None
            raise KafkaQueueError(str(error))
        return QueuedMessage(value=message.value(), handle=message)

    async def ack(self, message: QueuedMessage) -> None:
        try:
            await asyncio.to_thread(self._consumer.commit, message=message.handle, asynchronous=False)
        except KafkaException as error:
            # 커밋을 못 해도 sent_at은 적혔다. 다시 읽으면 sent_at을 보고 건너뛰므로 알림은 두 번 가지 않는다.
            raise KafkaQueueError(f"오프셋 커밋 실패: {error}") from None

    def close(self) -> None:
        self._consumer.close()
