"""SlackNotifier는 Notifier 포트의 어댑터로, 응답이 200이 아니면 NotifyError를 던진다."""

import asyncio

import httpx
import pytest

from signals.adapters.notify.slack import SlackNotifier
from signals.services.ports import NotifyError


def _send(status: int) -> dict:
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["json"] = request.content.decode()
        return httpx.Response(status, text="ok")

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            await SlackNotifier("https://hooks.example/abc", http=client).send("안녕")

    asyncio.run(scenario())
    return seen


def test_posts_text_as_json():
    seen = _send(200)
    assert seen["url"] == "https://hooks.example/abc"
    assert '"text"' in seen["json"]


def test_non_200_is_notify_error():
    with pytest.raises(NotifyError):
        _send(500)
