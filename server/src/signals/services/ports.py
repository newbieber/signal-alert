"""포트: services가 저장소와 외부 시스템에 바라는 기능을 적은 인터페이스. 구현체는 adapters/에 있다 (ADR-0020).

services는 이 파일의 인터페이스만 안다. 토스, KIS, 슬랙, FCM, 구글 같은 이름은
구현체 파일과 조립 지점(create_app·cli)에만 나온다. 테스트에서는 가짜 구현체를 주입한다.
"""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol

from signals.domain.accounts.membership import AccessRecord, Member, VerifiedIdentity
from signals.domain.checking.market import Candle


class RepositoryConflict(Exception):
    """유니크 제약에 걸려 저장하지 못했을 때 던진다. 어떤 DB를 쓰든 이 예외 하나로 올라온다."""


class SymbolRepository(Protocol):
    async def list_codes(self) -> tuple[str, ...]:
        """저장된 종목 코드를 돌려준다."""


# 열 때마다 새 DB 세션으로 저장소를 만들어 주는 함수. `async with symbols() as repo:`로 쓴다.
# 시세를 받는 동안 DB 연결을 붙잡고 있지 않도록, 종목을 읽는 짧은 시간에만 연다 (ADR-0020).
SymbolRepositoryFactory = Callable[[], AbstractAsyncContextManager[SymbolRepository]]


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


class NotifyError(Exception):
    """알림을 보내지 못했을 때 던진다. 채널이 무엇이든 이 예외 하나로 올라온다."""


class Notifier(Protocol):
    """알림 한 건을 보내는 채널. 지금은 슬랙이고, 다음은 FCM 푸시다."""

    async def send(self, text: str) -> None:
        """실패하면 NotifyError를 던진다."""
