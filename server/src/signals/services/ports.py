"""포트: services가 저장소와 외부 시스템에 바라는 기능을 적은 인터페이스. 구현체는 adapters/에 있다 (ADR-0020).

services는 이 파일의 인터페이스만 안다. 토스, KIS, 슬랙, FCM, 구글 같은 이름은
구현체 파일과 조립 지점(create_app·cli)에만 나온다. 테스트에서는 가짜 구현체를 주입한다.
"""

from collections.abc import Awaitable, Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Protocol

from signals.domain.accounts.membership import AccessRecord, Member, VerifiedIdentity
from signals.domain.accounts.session import StoredSession
from signals.domain.checking.alert import Delivery, OutboxAlert, PendingAlert
from signals.domain.checking.alert_request import AlertRequest
from signals.domain.checking.check_run import ClaimedRun
from signals.domain.checking.market import Candle
from signals.domain.checking.settings import StoredSetting
from signals.domain.checking.system import Value
from signals.domain.stocks.chart import DailyBar
from signals.domain.stocks.listing import FoundStock, ListedStock, StoredStock
from signals.domain.support.notice import Notice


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

    async def search(self, query: str, limit: int, views_since: date) -> list[FoundStock]:
        """이름·코드가 query로 시작하는 것 먼저, 이름 가운데 들어간 것 다음. 그 안에서 views_since 이후 조회 수 합이 많은 순,
        같으면 이름순.

        query의 %·_는 글자 그대로 찾는다. 상장 폐지 종목도 같은 순서로 섞는다 (stock.md 3번).
        """

    async def add_views(self, counts: dict[tuple[int, date], int]) -> None:
        """(종목, 날짜)별 조회 수를 더한다(덮어쓰지 않음). 쓰기는 commit을 불러야 반영된다."""

    async def drop_views_before(self, day: date) -> int:
        """day보다 오래된 날짜별 조회 수를 지운다. 지운 줄 수."""

    async def add(self, stock_id: int, method: str, at: datetime) -> bool:
        """넣었으면 True, 이미 있으면 False."""

    async def remove(self, stock_id: int) -> int:
        """그 종목의 요청을 모두 빼고, 뺀 수를 돌려준다."""

    async def commit(self) -> None: ...


class StockRepository(Protocol):
    """종목 목록(stocks) 저장소. 쓰기는 commit을 불러야 반영된다."""

    async def stock_by_symbol(self, symbol: str) -> StoredStock | None: ...

    async def sync_exchange(self, exchange: str, stocks: list[ListedStock], at: datetime) -> tuple[int, int, int, int]:
        """그 거래소 목록으로 바꾼다. 새 종목은 넣고, 있던 종목은 고치고, 목록에 없는 종목은 is_listed를 끈다.

        티커가 바뀐 종목은 isin_code로 같은 행을 찾아 symbol만 고친다(행의 id가 그대로다).
        행은 지우지 않는다. (넣은 수, 고친 수, 티커를 고친 수, 끈 수)를 돌려준다.
        """

    async def commit(self) -> None: ...


class CandleRepository(Protocol):
    """저장한 봉(daily_candles)과 백필 완료 기록(candle_backfills) 저장소 (ADR-0023). 쓰기는 commit을 불러야 반영된다.

    쪽(200봉) 하나는 save_daily 한 번 + commit 한 번으로 넣는다. 절반만 들어가면 가장 오래된 날짜 위쪽에 구멍이 생겨도 모른다.
    """

    async def save_daily(self, stock_id: int, market: str, candles: list[Candle], now: datetime) -> int:
        """끝난 일봉을 덮어쓰며 넣는다(upsert, 키는 그 시장 기준 거래일). 마감 전 봉을 걸러 내는 일은 부르는 쪽이 한다.

        같은 날이 이미 있으면 값과 updated_at을 고친다. 두 실행이 같은 봉을 동시에 넣어도 둘 다 성공한다. 받은 봉 수를 돌려준다.
        """

    async def oldest_session_date(self, stock_id: int) -> date | None:
        """저장된 가장 오래된 거래일. 없으면 None. 백필은 여기부터 과거로 이어 받는다."""

    async def newest_session_date(self, stock_id: int) -> date | None:
        """저장된 가장 최신 거래일. 없으면 None. 매일 수집은 받은 쪽이 여기와 겹치면 멈춘다."""

    async def daily_close(self, stock_id: int, session_date: date) -> Decimal | None:
        """저장한 그날 종가. 없으면 None. 매일 수집이 겹치는 봉을 새로 받은 값과 비교해 보정(분할·배당)을 알아챈다."""

    async def drop_history_before(self, stock_id: int, session_date: date, interval: str) -> int:
        """그날보다 과거의 봉과 그 종목의 백필 완료 기록을 지운다. 지운 봉 수를 돌려준다.

        보정이 생겨 옛 기준으로 남은 과거를 지울 때 쓴다. 새 기준 최신 쪽과 같은 트랜잭션에서 부른다.
        그러면 옛 기준과 새 기준이 섞이는 순간이 없고, 다음 백필이 가장 오래된 거래일부터 새 기준으로 다시 채운다.
        """

    async def is_backfilled(self, stock_id: int, interval: str) -> bool: ...

    async def daily_page(self, stock_id: int, before: date | None, limit: int) -> tuple[list[DailyBar], bool]:
        """before보다 이전(before 날은 빼고)의 최근 limit개를 오래된 순으로, 그리고 그보다 과거가 더 있는지.

        before가 None이면 가장 최신부터. 차트 API가 과거로 밀 때 쪽 단위로 읽는다.
        """

    async def unfinished_backfills(self, interval: str) -> list[StoredStock]:
        """봉은 있는데 백필 완료 기록이 없는 종목. 차트로 처음 연 종목이 여기 들어와 다음 백필이 채운다."""

    async def mark_backfilled(self, stock_id: int, interval: str, now: datetime) -> None:
        """백필이 끝났다고 적는다. 이미 있으면 completed_at만 고친다."""

    async def commit(self) -> None: ...


# 열 때마다 새 DB 세션으로 저장소를 만들어 주는 함수. `async with stocks() as repo:`로 쓴다.
# 외부 API를 기다리는 동안 DB 연결을 붙잡고 있지 않도록, 쓰는 짧은 시간에만 연다 (ADR-0020).
StockRepositoryFactory = Callable[[], AbstractAsyncContextManager[StockRepository]]
AlertRequestRepositoryFactory = Callable[[], AbstractAsyncContextManager[AlertRequestRepository]]
CandleRepositoryFactory = Callable[[], AbstractAsyncContextManager[CandleRepository]]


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
    async def session_by_token_hash(self, token_hash: str) -> StoredSession | None: ...
    async def touch_session(self, token_hash: str, at: datetime) -> None: ...
    async def delete_expired_sessions(self, created_before: datetime, used_before: datetime) -> int: ...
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


class RateLimited(MarketDataError):
    """요청 한도에 걸렸다(HTTP 429). retry_after는 출처가 권한 대기 초, 알려 주지 않았으면 None.

    토스의 한도는 종목마다가 아니라 API 묶음(캔들은 MARKET_DATA_CHART)에 걸린다. 그래서 다른 종목으로 넘어가도 또 걸린다.
    """

    def __init__(self, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


@dataclass(frozen=True)
class CandlePage:
    """일봉 한 쪽. candles는 오래된 순. next_before는 그다음(더 과거) 쪽을 받을 때 넘길 값이고, 마지막 쪽이면 None."""

    candles: list[Candle]
    next_before: datetime | None


class DailyCandleReader(Protocol):
    """매일 검사가 판정에 쓸 일봉을 읽는 곳. 매일 검사는 저장한 일봉(daily_candles)을, 미리 보기는 토스를 바로 쓴다."""

    async def fetch_daily(self, symbol: str, count: int = 200) -> list[Candle]:
        """일봉을 오래된 순으로 최근 count개. 실패하면 MarketDataError."""


class MarketDataSource(Protocol):
    """일봉 시세 출처. 토큰 발급과 인증은 구현체가 내부에서 처리한다."""

    async def fetch_daily(self, symbol: str, count: int = 200) -> list[Candle]:
        """일봉을 오래된 순으로 돌려준다. 마지막 봉은 아직 장이 끝나지 않은 장중 봉일 수 있다.

        실패하면 MarketDataError를 던진다.
        """

    async def fetch_daily_page(self, symbol: str, before: datetime | None, count: int = 200) -> CandlePage:
        """before 시각과 같거나 이전인 일봉 한 쪽(inclusive). before가 None이면 가장 최신 쪽(장중 봉이 있을 수 있다).

        한도에 걸리면 RateLimited, 그 밖의 실패는 MarketDataError를 던진다.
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


class ViewCounterError(Exception):
    """조회 수 저장소(Redis)에 닿지 못했다. 조회 수는 잃어도 되므로 부르는 쪽은 로그만 남기고 계속한다."""


class ViewCounter(Protocol):
    """종목 상세 조회 수를 세는 곳 (ADR-0025). 지금은 Redis가 구현한다.

    같은 사람이 같은 날 같은 종목을 여러 번 열어도 한 번만 센다. viewer는 회원 ID나 기기 ID를 알아볼 수 없게 해시한 값이다.
    """

    async def record(self, stock_id: int, viewer: str, day: date) -> bool:
        """오늘 이 사람이 처음 연 것이면 세고 True, 이미 셌으면 False."""

    async def take(self) -> dict[tuple[int, date], int]:
        """쌓인 (종목, 날짜)별 숫자를 꺼내고 지운다. 꺼내는 사이에 들어온 조회는 다음 번에 나온다."""


class SettingsRepository(Protocol):
    """회원 설정(member_settings, ADR-0028). 쓰기는 commit을 불러야 반영된다."""

    async def get(self, member_id: str, scope: str) -> StoredSetting | None: ...

    async def save(
        self, member_id: str, scope: str, overrides: dict[str, Value], alerts: list[str] | None, at: datetime
    ) -> None:
        """그 회원의 그 범위를 통째로 바꾼다(있으면 덮고 없으면 넣는다)."""

    async def list_for(self, member_id: str) -> list[tuple[str, StoredSetting]]:
        """그 회원이 저장한 범위 전부 (scope, 저장한 것). 열람에 쓴다."""

    async def commit(self) -> None: ...


@dataclass(frozen=True)
class UsageCounts:
    """기간 [since, until) 안의 건수. `_total`로 끝나는 값만 기간과 상관없는 지금의 수다."""

    members_total: int
    signups: int
    logins: int
    settings_members_total: int  # 내 수치를 하나라도 저장한 회원 수
    settings_saved: int  # 기간 안에 내 수치를 저장하거나 고친 건수
    alert_stocks_total: int  # 매일 검사하는 종목 수
    stock_views: int
    stocks_viewed: int  # 한 번이라도 조회된 종목 수
    alerts_fired: int
    alerts_sent: int
    runs_succeeded: int
    runs_failed: int


class RateCounterError(Exception):
    """요청 횟수를 세는 곳(Redis)에 닿지 못했다. 부르는 쪽은 막지 않고 통과시킨다 (ADR-0040)."""


class RateCounter(Protocol):
    """요청 횟수를 세는 곳 (ADR-0040). Redis가 있으면 Redis, 없으면 이 프로세스의 메모리다."""

    async def hit(self, key: str, window_seconds: int) -> tuple[int, int]:
        """key를 한 번 세고 (이번 창의 횟수, 창이 끝나기까지 남은 초)를 돌려준다. 닿지 못하면 RateCounterError."""
        ...

    async def close(self) -> None: ...


class UsageReader(Protocol):
    """사용 지표용 건수를 센다 (ADR-0037). 회원을 알아볼 수 있는 값은 돌려주지 않는다."""

    async def count(self, since: datetime, until: datetime) -> UsageCounts: ...


class NoticeRepository(Protocol):
    """공지 저장소 (ADR-0038). 쓰기는 commit을 불러야 반영된다."""

    async def add(self, title: str, body: str, starts_at: datetime, ends_at: datetime | None) -> int:
        """넣은 공지의 번호를 돌려준다."""
        ...

    async def remove(self, notice_id: int) -> bool: ...

    async def list_all(self) -> list[Notice]:
        """새 것부터. 끝난 공지도 포함한다."""
        ...

    async def commit(self) -> None: ...


NoticeRepositoryFactory = Callable[[], AbstractAsyncContextManager[NoticeRepository]]
