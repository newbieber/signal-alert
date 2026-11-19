"""소비자: 큐(Kafka)에서 알림 번호를 읽어 슬랙에 보낸다 (ADR-0019). 입구는 `--consume`.

순서는 "읽기 → 보내기 → sent_at 기록 → ack(오프셋 커밋)"이다(2026-11-19 사용자 결정).
ack를 먼저 하면 보내기 전에 죽었을 때 그 메시지를 다시 읽지 않아 알림이 조용히 빠진다.
ack를 맨 뒤에 두면 죽은 자리에 따라 이렇게 된다.
- 보내기 전: 다시 읽고 보낸다.
- 보낸 뒤 sent_at 기록 전: 다시 읽고 한 번 더 보낸다(at-least-once, 릴레이와 같은 선택).
- sent_at 기록 뒤 ack 전: 다시 읽지만 sent_at이 차 있어 보내지 않는다.

보내기가 실패하면 다음 메시지로 넘어가지 않고 같은 메시지를 기다렸다가 다시 보낸다. 슬랙이 잠깐 죽어도 빠지지 않는다.
DB가 죽으면 예외가 그대로 올라가 프로세스가 멈춘다. ack 전이므로 다시 켜면 그 메시지부터 읽는다.
"""

import asyncio
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from signals.domain.checking.alert import Delivery, OutboxAlert, decode_alert_message
from signals.services.ports import AlertDeliveries, AlertQueue, Notifier, NotifyError, QueuedMessage, QueueError
from signals.services.schedule import log

# 보내기 실패 뒤 다시 보낼 때까지 기다리는 초. 계속 실패하면 마지막 값으로 계속 기다린다.
RETRY_WAITS: tuple[float, ...] = (1, 2, 5, 10, 30)
# 큐에서 읽지 못했을 때(브로커가 안 뜸 등) 다시 읽을 때까지 기다리는 초.
QUEUE_RETRY_WAIT: float = 5


@dataclass
class ConsumeReport:
    sent: int = 0
    already_sent: int = 0
    skipped: int = 0  # 읽을 수 없는 메시지, 행이 없는 번호


async def consume_alerts(
    queue: AlertQueue,
    deliveries: AlertDeliveries,
    notifier: Notifier,
    stop: asyncio.Event,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    write: Callable[[str], None] = log,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    retry_waits: Sequence[float] = RETRY_WAITS,
) -> ConsumeReport:
    """stop이 켜질 때까지 메시지를 하나씩 처리한다. 처리를 끝낸 메시지만 ack한다."""
    report = ConsumeReport()
    while not stop.is_set():
        try:
            message = await queue.receive()
        except QueueError as error:
            write(f"큐에서 읽지 못했습니다. {QUEUE_RETRY_WAIT:g}초 뒤 다시 읽습니다: {error}")
            await sleep(QUEUE_RETRY_WAIT)
            continue
        if message is None:
            continue
        if not await _handle(message, deliveries, notifier, stop, clock, write, sleep, retry_waits, report):
            break  # 다시 보내려고 기다리는 중에 멈췄다. ack하지 않으므로 다음에 다시 읽는다
        try:
            await queue.ack(message)
        except QueueError as error:
            # sent_at은 이미 적혔다. 다시 읽더라도 보내지 않으므로 멈추지 않고 다음 메시지로 간다.
            write(f"ack 실패, 다시 읽으면 sent_at을 보고 건너뜁니다: {error}")
    return report


async def _handle(
    message: QueuedMessage,
    deliveries: AlertDeliveries,
    notifier: Notifier,
    stop: asyncio.Event,
    clock: Callable[[], datetime],
    write: Callable[[str], None],
    sleep: Callable[[float], Awaitable[None]],
    retry_waits: Sequence[float],
    report: ConsumeReport,
) -> bool:
    """메시지 하나를 끝까지 처리하면 True. 다시 보내려고 기다리다가 stop이 켜지면 False."""
    alert_id = decode_alert_message(message.value)
    if alert_id is None:
        report.skipped += 1
        write(f"읽을 수 없는 메시지라 건너뜁니다: {message.value!r}")
        return True

    async def send(alert: OutboxAlert) -> None:
        await notifier.send(alert.text)

    attempt = 0
    while True:
        try:
            outcome = await deliveries.deliver(alert_id, send, clock())
            break
        except NotifyError as error:
            wait = retry_waits[min(attempt, len(retry_waits) - 1)]
            attempt += 1
            write(f"alert {alert_id} 보내기 실패({attempt}번째), {wait:g}초 뒤 다시 보냅니다: {error}")
            await sleep(wait)
            if stop.is_set():
                return False

    if outcome is Delivery.SENT:
        report.sent += 1
        write(f"alert {alert_id} 보냄")
    elif outcome is Delivery.ALREADY_SENT:
        report.already_sent += 1
        write(f"alert {alert_id}는 이미 보냈습니다. 같은 메시지를 다시 읽은 것이라 건너뜁니다.")
    else:
        report.skipped += 1
        write(f"alert {alert_id} 행이 없어 건너뜁니다.")
    return True
