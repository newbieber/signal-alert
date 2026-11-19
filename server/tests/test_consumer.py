"""소비자: 큐에서 알림 번호를 읽어 슬랙에 보낸다 (ADR-0019, services/consumer_service.py).

순서는 읽기 → 보내기 → sent_at 기록 → ack다. 진짜 Kafka 대신 가짜 큐를 쓴다.
가짜 큐는 넣은 메시지를 다 읽으면 stop을 켠다. "ack 전에 죽어서 다시 읽음"은 같은 메시지를 한 번 더 넣어 재현한다.
"""

import asyncio

from sqlalchemy import select

from signals.adapters.db.check_run_repo import SqlAlchemyAlertOutbox
from signals.adapters.db.tables import AlertRow
from signals.domain.checking.alert import decode_alert_message, encode_alert_message
from signals.services.check_service import execute_daily_check
from signals.services.consumer_service import QUEUE_RETRY_WAIT, consume_alerts
from signals.services.ports import NotifyError, QueuedMessage, QueueError
from signals.services.relay_service import relay_alerts
from tests.test_check_runs import FakePublisher, Requests, _with_runs
from tests.test_check_service import NOW, FakeMarketData


class FakeQueue:
    def __init__(self, values: list[bytes | None], events: list[str], fail_first_receive: bool = False) -> None:
        self._messages = [QueuedMessage(value=value, handle=index) for index, value in enumerate(values)]
        self._events = events
        self._fail_first_receive = fail_first_receive
        self.stop = asyncio.Event()

    async def receive(self) -> QueuedMessage | None:
        if self._fail_first_receive:
            self._fail_first_receive = False
            raise QueueError("브로커가 안 뜸")
        if not self._messages:
            self.stop.set()
            return None
        return self._messages.pop(0)

    async def ack(self, message: QueuedMessage) -> None:
        self._events.append(f"ack {message.handle}")


class FlakyNotifier:
    """처음 failures번은 실패하고 그다음부터 보낸다."""

    def __init__(self, events: list[str], failures: int = 0) -> None:
        self._events = events
        self._failures = failures

    async def send(self, text: str) -> None:
        if self._failures:
            self._failures -= 1
            self._events.append("send failed")
            raise NotifyError("웹훅 거절")
        self._events.append(f"send {text.split()[0]}")


async def _sent_at(session_factory) -> list[bool]:
    async with session_factory() as session:
        rows = await session.execute(select(AlertRow.sent_at).order_by(AlertRow.id))
    return [sent is not None for (sent,) in rows]


def _consume(values=None, failures: int = 0, fail_first_receive: bool = False, stop_while_retrying: bool = False):
    """검사 → 릴레이로 알림 2개(SOXL, TQQQ)를 넣고, 릴레이가 넣은 메시지(또는 values)를 소비자가 읽는다."""

    async def scenario(runs, session_factory):
        await execute_daily_check(Requests("SOXL", "TQQQ"), runs, FakeMarketData(first_drop=True), clock=lambda: NOW)
        publisher = FakePublisher()
        outbox = SqlAlchemyAlertOutbox(session_factory)
        await relay_alerts(outbox, publisher, clock=lambda: NOW, write=lambda _: None)
        events: list[str] = []
        queue = FakeQueue(
            publisher.messages if values is None else values(publisher.messages), events, fail_first_receive
        )
        waits: list[float] = []

        async def sleep(seconds: float) -> None:
            waits.append(seconds)
            if stop_while_retrying:
                queue.stop.set()

        report = await consume_alerts(
            queue, outbox, FlakyNotifier(events, failures), queue.stop, lambda: NOW, lambda _: None, sleep, (1, 2)
        )
        return report, events, waits, await _sent_at(session_factory)

    return _with_runs(scenario)


def test_consumer_sends_each_alert_then_acks():
    report, events, _, sent = _consume()
    assert report.sent == 2
    assert events == ["send [SOXL]", "ack 0", "send [TQQQ]", "ack 1"]  # 보낸 뒤에만 ack
    assert sent == [True, True]


def test_reading_the_same_message_again_does_not_send_twice():
    """sent_at을 적은 뒤 ack 전에 죽으면 다시 켰을 때 같은 메시지를 또 읽는다. sent_at이 막는다."""
    report, events, _, sent = _consume(values=lambda messages: messages + messages)
    assert (report.sent, report.already_sent) == (2, 2)
    assert [event for event in events if event.startswith("send")] == ["send [SOXL]", "send [TQQQ]"]
    assert events.count("ack 2") == 1 and events.count("ack 3") == 1  # 이미 보낸 것도 ack해서 넘어간다
    assert sent == [True, True]


def test_send_failure_retries_the_same_message_before_moving_on():
    report, events, waits, sent = _consume(failures=3)
    assert report.sent == 2
    assert events[:5] == ["send failed", "send failed", "send failed", "send [SOXL]", "ack 0"]
    assert waits == [1, 2, 2]  # 기다림은 마지막 값에서 멈춘다
    assert sent == [True, True]


def test_stopping_while_waiting_to_retry_does_not_ack():
    report, events, _, sent = _consume(failures=1, stop_while_retrying=True)
    assert report.sent == 0
    assert events == ["send failed"]  # ack하지 않았으므로 다시 켜면 이 메시지부터 읽는다
    assert sent == [False, False]


def test_unreadable_message_and_missing_alert_are_skipped_and_acked():
    report, events, _, sent = _consume(values=lambda _: [b"not json", None, encode_alert_message(999)])
    assert report.skipped == 3
    assert events == ["ack 0", "ack 1", "ack 2"]  # 계속 다시 읽으면 뒤 메시지가 막히므로 건너뛴다
    assert sent == [False, False]


def test_queue_read_failure_waits_and_reads_again():
    report, _, waits, _ = _consume(fail_first_receive=True)
    assert waits == [QUEUE_RETRY_WAIT]
    assert report.sent == 2


def test_message_carries_only_the_alert_id():
    assert encode_alert_message(42) == b'{"alert_id": 42}'
    assert decode_alert_message(encode_alert_message(42)) == 42
    for bad in (None, b"", b"\xff", b"[]", b'{"alert_id": "42"}', b'{"alert_id": true}', b'{"alert_id": 0}', b"{}"):
        assert decode_alert_message(bad) is None
