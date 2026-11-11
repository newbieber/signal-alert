"""알림을 보내지 않고 터미널에만 출력하는 Notifier 구현체. `signal --once --no-notify`에서 쓴다."""

from collections.abc import Callable


class ConsoleNotifier:
    def __init__(self, write: Callable[[str], None]) -> None:
        self._write = write

    async def send(self, text: str) -> None:
        self._write("알림 본문 (보내지 않음)\n" + text)
