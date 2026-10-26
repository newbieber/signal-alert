"""슬랙 인커밍 웹훅으로 글 한 통을 보낸다."""

import json
import urllib.error
import urllib.request


class SlackError(Exception):
    pass


def post_message(webhook_url: str, text: str) -> None:
    body = json.dumps({"text": text}).encode()
    request = urllib.request.Request(
        webhook_url,
        data=body,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            if response.status != 200:
                raise SlackError(f"HTTP {response.status}")
    except urllib.error.HTTPError as error:
        raise SlackError(f"HTTP {error.code}") from None
    except urllib.error.URLError as error:
        raise SlackError(f"슬랙 연결 실패: {error.reason}") from None
