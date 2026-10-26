"""저장소가 지켜야 하는 모양. 구현은 SQLAlchemy나 외부 API가 한다."""

from typing import Protocol


class SymbolRepository(Protocol):
    async def list_codes(self) -> tuple[str, ...]:
        """저장된 종목 코드."""
