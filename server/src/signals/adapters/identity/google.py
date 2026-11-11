"""구글 인증 코드를 사용자 번호로 바꾼다.

브라우저가 보낸 코드만 받고, 구글 토큰 엔드포인트가 HTTPS로 돌려준 id_token만 읽는다.
접속 토큰과 이름은 저장하지 않으며, 요청 범위(scope)는 openid와 email뿐이다.
"""

import base64
import json
import time

import httpx

from signals.domain.accounts.membership import (
    GOOGLE_CONFIG,
    GOOGLE_REJECTED,
    GoogleNotConfigured,
    SignupRejected,
    VerifiedIdentity,
    assert_redirect,
)

TOKEN_URL = "https://oauth2.googleapis.com/token"


class GoogleIdentity:
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        http: httpx.AsyncClient | None = None,
    ) -> None:
        self._client_id = client_id
        self._client_secret = client_secret
        self._http = http

    async def exchange(self, code: str, redirect_uri: str) -> VerifiedIdentity:
        if not self._client_id or not self._client_secret:
            raise GoogleNotConfigured(GOOGLE_CONFIG)
        assert_redirect(redirect_uri)
        if self._http is not None:
            return await self._exchange_with(self._http, code, redirect_uri)
        async with httpx.AsyncClient(timeout=10) as client:
            return await self._exchange_with(client, code, redirect_uri)

    async def _exchange_with(self, client: httpx.AsyncClient, code: str, redirect_uri: str) -> VerifiedIdentity:
        response = await client.post(
            TOKEN_URL,
            data={
                "code": code,
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        if response.status_code != 200:
            raise SignupRejected(GOOGLE_REJECTED)
        body = response.json()
        id_token = body.get("id_token") if isinstance(body, dict) else None
        if not isinstance(id_token, str):
            raise SignupRejected(GOOGLE_REJECTED)
        return identity_from_id_token(id_token, self._client_id, int(time.time()))


def identity_from_id_token(id_token: str, client_id: str, now: int) -> VerifiedIdentity:
    claims = _decode_payload(id_token)
    if claims.get("aud") != client_id:
        raise SignupRejected(GOOGLE_REJECTED)
    if claims.get("iss") not in {"accounts.google.com", "https://accounts.google.com"}:
        raise SignupRejected(GOOGLE_REJECTED)
    exp = claims.get("exp")
    if not isinstance(exp, int) or exp <= now:
        raise SignupRejected(GOOGLE_REJECTED)
    subject = claims.get("sub")
    if not isinstance(subject, str) or not subject or len(subject) > 255:
        raise SignupRejected(GOOGLE_REJECTED)
    return VerifiedIdentity(provider="google", subject=subject, email=_email(claims))


def _email(claims: dict) -> str | None:
    email = claims.get("email")
    verified = claims.get("email_verified")
    if not isinstance(email, str) or verified not in {True, "true"}:
        return None
    if "@" not in email or len(email) > 320:
        return None
    return email


def _decode_payload(id_token: str) -> dict:
    parts = id_token.split(".")
    if len(parts) != 3:
        raise SignupRejected(GOOGLE_REJECTED)
    segment = parts[1]
    padded = segment + "=" * (-len(segment) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        body = json.loads(raw)
    except (ValueError, json.JSONDecodeError) as error:
        raise SignupRejected(GOOGLE_REJECTED) from error
    if not isinstance(body, dict):
        raise SignupRejected(GOOGLE_REJECTED)
    return body
