"""릴레이: alerts(outbox)에서 아직 보내지 않은 알림을 꺼내 보낸다 (ADR-0019).

검사는 알림을 보내지 않고 alerts 행만 넣는다. 보내기는 커밋이 끝난 뒤 여기서 한다.
그래서 "검사 기록은 남았는데 알림은 못 보냄"이나 "보냈는데 기록이 없음" 같은 틈이 DB 안에서 생기지 않는다.

지금은 Notifier(슬랙)로 바로 보낸다. 다음 단계에서 보내는 곳이 Kafka 토픽으로 바뀌고, 슬랙은 소비자가 보낸다.
보낸 뒤 기록 전에 죽으면 다음에 한 번 더 보낸다(at-least-once). 빠뜨리는 것보다 한 번 더 가는 쪽을 고른 것이다.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from signals.domain.checking.alert import OutboxAlert
from signals.services.ports import AlertOutbox, Notifier, NotifyError
from signals.services.schedule import log


@dataclass
class RelayReport:
    sent: int = 0
    failed: bool = False


async def relay_alerts(
    outbox: AlertOutbox,
    notifier: Notifier,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    write: Callable[[str], None] = log,
) -> RelayReport:
    """안 보낸 알림을 오래된 것부터 모두 보낸다. 보내기가 실패하면 멈추고, 남은 것은 다음 실행이 보낸다."""
    report = RelayReport()

    async def send(alert: OutboxAlert) -> None:
        await notifier.send(alert.text)

    while True:
        try:
            alert = await outbox.publish_next(send, clock())
        except NotifyError as error:
            report.failed = True
            write(f"알림 보내기 실패, 남은 알림은 다음에 보냅니다: {error}")
            return report
        if alert is None:
            break
        report.sent += 1
        write(f"{alert.symbol} 알림 전송 (alert {alert.id})")
    if report.sent:
        write(f"알림 {report.sent}개 보냄")
    return report
