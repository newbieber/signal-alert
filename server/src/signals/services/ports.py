"""포트: services가 바깥(저장소와 외부 출처)에 바라는 모양. 구현은 adapters/가 한다 (ADR-0020).

services는 이 파일의 모양만 안다. 토스, KIS, 슬랙, FCM, 구글 같은 이름은
구현 파일과 create_app·cli에만 나온다. 테스트는 가짜를 넣는다.
"""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol

from signals.domain.accounts.membership import AccessRecord, Member, VerifiedIdentity
from signals.domain.checking.market import Candle


class RepositoryConflict(Exception):
    """유일 제약에 걸려 저장하지 못했다. 어느 DB든 이 예외 하나로 올라온다."""


class SymbolRepository(Protocol):
    async def list_codes(self) -> tuple[str, ...]:
        """저장된 종목 코드."""


# 열 때마다 새 DB 세션으로 저장소를 주는 함수. `async with symbols() as repo:`로 쓴다.
# 시세를 받는 동안 DB 연결을 붙잡지 않으려고, 종목을 읽는 짧은 동안만 연다 (ADR-0020).
SymbolRepositoryFactory = Callable[[], AbstractAsyncContextManager[SymbolRepository]]


class AccountRepository(Protocol):
    """회원, 세션, 접속기록. 쓰기는 commit을 불러야 남는다."""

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
        """쌓인 쓰기를 남긴다. 유일 제약에 걸리면 RepositoryConflict."""

    async def rollback(self) -> None: ...


class IdentitySource(Protocol):
    """소셜 로그인 공급자. 인증 코드를 확인된 식별로 바꾼다."""

    async def exchange(self, code: str, redirect_uri: str) -> VerifiedIdentity:
        """공급자가 확인한 식별. 브라우저가 적어 준 이메일은 받지 않는다."""


class MarketDataError(Exception):
    """시세를 받지 못했다. 출처가 무엇이든 이 예외 하나로 올라온다."""


class MarketDataSource(Protocol):
    """일봉을 주는 것. 토큰이나 인증은 구현이 안에서 처리한다."""

    async def fetch_daily(self, symbol: str, count: int = 200) -> list[Candle]:
        """오래된 순으로 정렬된 일봉. 마지막 봉은 아직 끝나지 않은 장중 봉일 수 있다.

        실패하면 MarketDataError를 던진다.
        """


class NotifyError(Exception):
    """알림을 보내지 못했다. 채널이 무엇이든 이 예외 하나로 올라온다."""


class Notifier(Protocol):
    """글 한 통을 보내는 것. 지금은 슬랙, 다음은 FCM 푸시."""

    async def send(self, text: str) -> None:
        """실패하면 NotifyError를 던진다."""
