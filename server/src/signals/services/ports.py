"""포트: services가 저장소와 외부 시스템에 바라는 기능을 적은 인터페이스. 구현체는 adapters/에 있다 (ADR-0020).

services는 이 파일의 인터페이스만 안다. 토스, KIS, 슬랙, FCM, 구글 같은 이름은
구현체 파일과 조립 지점(create_app·cli)에만 나온다. 테스트에서는 가짜 구현체를 주입한다.
"""

from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import date, datetime
from typing import Protocol

from signals.domain.accounts.membership import AccessRecord, Member, VerifiedIdentity
from signals.domain.checking.alert import Delivery, OutboxAlert, PendingAlert
from signals.domain.checking.alert_request import AlertRequest
from signals.domain.checking.check_run import ClaimedRun
from signals.domain.checking.market import Candle
from signals.domain.stocks.listing import ListedStock, StoredStock


class RepositoryConflict(Exception):
    """유니크 제약에 걸려 저장하지 못했을 때 던진다. 어떤 DB를 쓰든 이 예외 하나로 올라온다."""


class AlertRequestSource(Protocol):
    """매일 검사가 볼 알림 요청 목록. 지금은 alert_requests 테이블이 구현한다 (ADR-0022)."""

    async def list_requests(self) -> tuple[AlertRequest, ...]: ...


class CheckRunRepository(Protocol):
    """매일 검사 실행 기록(check_runs). 같은 시장·거래일 검사가 한 번만 진행되게 한다 (ADR-0019, domain/checking/check_run.py)."""

    async def claim(self, market: str, session_date: date, now: datetime, stale_before: datetime) -> ClaimedRun | None:
        """이 검사를 맡으면 ClaimedRun, 다른 실행이 돌고 있거나 이미 끝났으면 None.

        행이 없으면 넣고, failed이거나 started_at이 stale_before보다 오래된 running이면 넘겨받는다.
        판단은 DB가 한다(유일 제약, 조건부 UPDATE). 여러 프로세스가 동시에 불러도 하나만 맡는다.
        """

    async def finish(self, run: ClaimedRun, status: str, now: datetime) -> bool:
        """상태를 succeeded·failed로 고친다. 그사이 다른 실행이 넘겨받았으면 고치지 않고 False."""

    async def complete(self, run: ClaimedRun, status: str, alerts: list[PendingAlert], now: datetime) -> int | None:
        """보낼 알림(alerts outbox)과 상태를 **한 트랜잭션**에 저장하고, 새로 넣은 알림 수를 돌려준다.

        이미 있는 알림(같은 중복 막기 키)은 건너뛴다. 그사이 다른 실행이 넘겨받았으면 아무것도 저장하지 않고 None.
        """


class AlertOutbox(Protocol):
    """아직 보내지 않은 알림(alerts.published_at이 빈 행)을 하나씩 보내는 저장소 (ADR-0019 릴레이)."""

    async def publish_next(self, send: Callable[[OutboxAlert], Awaitable[None]], now: datetime) -> OutboxAlert | None:
        """가장 오래된 안 보낸 알림 하나를 잠그고 send를 부른 뒤 보냈다고 기록한다. 없으면 None.

        다른 릴레이가 잠근 행은 건너뛴다. send가 예외를 던지면 기록하지 않고 예외를 그대로 올린다(다음에 다시 보낸다).
        보낸 뒤 기록 전에 죽으면 다음에 한 번 더 보낸다(at-least-once).
        """


class AlertDeliveries(Protocol):
    """소비자가 알림 한 건을 정확히 한 번 보낸 것으로 기록하는 저장소 (alerts.sent_at, ADR-0019 소비자)."""

    async def deliver(self, alert_id: int, send: Callable[[OutboxAlert], Awaitable[None]], now: datetime) -> Delivery:
        """그 알림 행을 잠그고, sent_at이 비어 있을 때만 send를 부른 뒤 sent_at을 적어 커밋한다.

        이미 sent_at이 있으면 send를 부르지 않는다. 같은 메시지를 두 번 읽어도 슬랙에는 한 번 간다(멱등 소비자).
        send가 예외를 던지면 기록하지 않고 예외를 그대로 올린다.
        """


class AlertRequestRepository(Protocol):
    """알림 요청을 넣고 빼는 저장소. 쓰기는 commit을 불러야 반영된다."""

    async def stock_by_symbol(self, symbol: str) -> StoredStock | None: ...

    async def add(self, stock_id: int, method: str, at: datetime) -> bool:
        """넣었으면 True, 이미 있으면 False."""

    async def remove(self, stock_id: int) -> int:
        """그 종목의 요청을 모두 빼고, 뺀 수를 돌려준다."""

    async def commit(self) -> None: ...


class StockRepository(Protocol):
    """종목 목록(stocks) 저장소. 쓰기는 commit을 불러야 반영된다."""

    async def sync_exchange(self, exchange: str, stocks: list[ListedStock], at: datetime) -> tuple[int, int, int, int]:
        """그 거래소 목록으로 바꾼다. 새 종목은 넣고, 있던 종목은 고치고, 목록에 없는 종목은 is_listed를 끈다.

        티커가 바뀐 종목은 isin_code로 같은 행을 찾아 symbol만 고친다(행의 id가 그대로다).
        행은 지우지 않는다. (넣은 수, 고친 수, 티커를 고친 수, 끈 수)를 돌려준다.
        """

    async def commit(self) -> None: ...


# 열 때마다 새 DB 세션으로 저장소를 만들어 주는 함수. `async with stocks() as repo:`로 쓴다.
# 외부 API를 기다리는 동안 DB 연결을 붙잡고 있지 않도록, 쓰는 짧은 시간에만 연다 (ADR-0020).
StockRepositoryFactory = Callable[[], AbstractAsyncContextManager[StockRepository]]
AlertRequestRepositoryFactory = Callable[[], AbstractAsyncContextManager[AlertRequestRepository]]


class AccountRepository(Protocol):
    """회원, 세션, 접속기록 저장소. 쓰기는 commit을 불러야 반영된다."""

    async def find(self, provider: str, subject: str) -> Member | None: ...
    async def insert(self, member: Member) -> None: ...
    async def update_email(self, member_id: str, email: str | None) -> None: ...
    async def update_marketing(self, member_id: str, opt_in: bool) -> None: ...
    async def set_suspended(self, member_id: str, suspended: bool) -> None: ...
    async def add_log(self, member_id: str, action: str, at: datetime) -> None: ...
    async def list_access(self, member_id: str) -> tuple[AccessRecord, ...]: ...
    async def save_session(self, member_id: str, token_hash: str, at: datetime) -> None: ...
    async def member_by_token_hash(self, token_hash: str) -> Member | None: ...
    async def delete_session(self, token_hash: str) -> None: ...
    async def erase(self, member_id: str, at: datetime) -> None: ...

    async def commit(self) -> None:
        """쌓인 쓰기를 반영한다. 유니크 제약에 걸리면 RepositoryConflict를 던진다."""

    async def rollback(self) -> None: ...


class IdentitySource(Protocol):
    """소셜 로그인 공급자. 인증 코드를 확인된 신원 정보로 바꾼다."""

    async def exchange(self, code: str, redirect_uri: str) -> VerifiedIdentity:
        """공급자가 확인한 신원 정보를 돌려준다. 브라우저가 보낸 이메일은 받지 않는다."""


class MarketDataError(Exception):
    """시세를 받지 못했을 때 던진다. 출처가 무엇이든 이 예외 하나로 올라온다."""


class MarketDataSource(Protocol):
    """일봉 시세 출처. 토큰 발급과 인증은 구현체가 내부에서 처리한다."""

    async def fetch_daily(self, symbol: str, count: int = 200) -> list[Candle]:
        """일봉을 오래된 순으로 돌려준다. 마지막 봉은 아직 장이 끝나지 않은 장중 봉일 수 있다.

        실패하면 MarketDataError를 던진다.
        """


class StockListSource(Protocol):
    """거래소별 상장 종목 목록 출처. 지금은 토스(`/api/v1/stocks/all`)다."""

    async def fetch_listed(self, exchange: str) -> list[ListedStock]:
        """그 거래소에 오늘 상장된 종목을 돌려준다. 실패하면 MarketDataError를 던진다."""


class NotifyError(Exception):
    """알림을 보내지 못했을 때 던진다. 채널이 무엇이든 이 예외 하나로 올라온다."""


class Notifier(Protocol):
    """알림 한 건을 보내는 채널. 지금은 슬랙이고, 다음은 FCM 푸시다."""

    async def send(self, text: str) -> None:
        """실패하면 NotifyError를 던진다."""


class QueueError(Exception):
    """큐에 넣거나 큐에서 읽지 못했을 때 던진다. 큐가 무엇이든(Kafka, 나중에 SQS) 이 예외 하나로 올라온다."""


class AlertPublisher(Protocol):
    """릴레이가 알림 메시지를 넣는 큐. 지금은 Kafka 토픽이다 (ADR-0019)."""

    async def publish(self, message: bytes) -> None:
        """큐가 받았다고 답할 때까지 기다린다. 답이 없거나 거절하면 QueueError를 던진다."""


@dataclass(frozen=True)
class QueuedMessage:
    """큐에서 읽은 메시지 하나. handle은 구현체가 ack할 때 쓰는 값이다(Kafka면 오프셋이 든 메시지)."""

    value: bytes | None
    handle: object


class AlertQueue(Protocol):
    """소비자가 알림 메시지를 읽는 큐."""

    async def receive(self) -> QueuedMessage | None:
        """잠깐 기다려도 메시지가 없으면 None. 읽지 못하면 QueueError를 던진다."""

    async def ack(self, message: QueuedMessage) -> None:
        """이 메시지까지 처리했다고 큐에 적는다(Kafka 오프셋 커밋). ack한 메시지는 다시 오지 않는다."""
