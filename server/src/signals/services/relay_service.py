"""릴레이: alerts(outbox)에서 아직 큐에 넣지 않은 알림을 꺼내 큐(Kafka)에 넣는다 (ADR-0019).

검사는 알림을 보내지 않고 alerts 행만 넣는다. 큐에 넣기는 커밋이 끝난 뒤 여기서 한다.
그래서 "검사 기록은 남았는데 알림은 없음"이나 "큐에는 있는데 기록이 없음" 같은 틈이 DB 안에서 생기지 않는다.

메시지에는 알림 번호만 담는다(domain/checking/alert.py). 슬랙에 보내는 일은 소비자(consumer_service.py)가 한다.
넣은 뒤 기록 전에 죽으면 다음에 한 번 더 넣는다(at-least-once). 같은 번호가 큐에 두 번 들어가도
소비자가 sent_at을 보고 한 번만 보낸다.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from signals.domain.checking.alert import OutboxAlert, encode_alert_message
from signals.services.ports import AlertOutbox, AlertPublisher, QueueError
from signals.services.schedule import log


@dataclass
class RelayReport:
    published: int = 0
    failed: bool = False


async def relay_alerts(
    outbox: AlertOutbox,
    publisher: AlertPublisher,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    write: Callable[[str], None] = log,
) -> RelayReport:
    """큐에 안 넣은 알림을 오래된 것부터 모두 넣는다. 넣기가 실패하면 멈추고, 남은 것은 다음 실행이 넣는다."""
    report = RelayReport()

    async def publish(alert: OutboxAlert) -> None:
        await publisher.publish(encode_alert_message(alert.id))

    while True:
        try:
            alert = await outbox.publish_next(publish, clock())
        except QueueError as error:
            report.failed = True
            write(f"알림을 큐에 넣지 못했습니다. 남은 알림은 다음에 넣습니다: {error}")
            return report
        if alert is None:
            break
        report.published += 1
        write(f"{alert.symbol} 알림을 큐에 넣음 (alert {alert.id})")
    if report.published:
        write(f"알림 {report.published}개를 큐에 넣음")
    return report
