"""슬랙 인커밍 웹훅으로 보내는 Notifier 구현체."""

import httpx

from signals.services.ports import NotifyError


class SlackError(NotifyError):
    pass


class SlackNotifier:
    def __init__(self, webhook_url: str, http: httpx.AsyncClient | None = None) -> None:
        self._webhook_url = webhook_url
        self._http = http

    async def send(self, text: str) -> None:
        if self._http is not None:
            await self._post(self._http, text)
            return
        async with httpx.AsyncClient(timeout=20) as client:
            await self._post(client, text)

    async def _post(self, client: httpx.AsyncClient, text: str) -> None:
        try:
            response = await client.post(self._webhook_url, json={"text": text})
        except httpx.HTTPError as error:
            raise SlackError(f"슬랙 연결 실패: {error}") from None
        if response.status_code != 200:
            raise SlackError(f"HTTP {response.status_code}")
