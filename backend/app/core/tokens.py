"""JWT access tokens, opaque refresh tokens and CSRF tokens (framework-free).

* Access token: short-lived HS256 JWT, sent only in an HttpOnly cookie.
* Refresh token: 256-bit random value, sent only in an HttpOnly cookie scoped to
  ``/api/auth``; the database stores its SHA-256 hash, never the token itself.
* CSRF token: random value in a readable cookie that the frontend echoes in the
  ``X-CSRF-Token`` header (double-submit pattern).
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt

ALGORITHM = "HS256"
TOKEN_TYPE_ACCESS = "access"


class InvalidTokenError(Exception):
    """The access token is missing, expired, malformed or has a bad signature."""


@dataclass(slots=True, frozen=True)
class AccessClaims:
    user_id: int
    role: str
    jti: str
    expires_at: datetime
    #: Naive UTC issue time (seconds precision), comparable with database timestamps.
    issued_at: datetime


def create_access_token(user_id: int, role: str, secret: str, ttl: timedelta, issuer: str = "tenderiq") -> tuple[str, datetime]:
    now = datetime.now(UTC)
    expires = now + ttl
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": TOKEN_TYPE_ACCESS,
        "iss": issuer,
        "iat": int(now.timestamp()),
        "nbf": int(now.timestamp()),
        "exp": int(expires.timestamp()),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, secret, algorithm=ALGORITHM), expires


def decode_access_token(token: str, secret: str, issuer: str = "tenderiq") -> AccessClaims:
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[ALGORITHM],
            issuer=issuer,
            options={"require": ["sub", "exp", "iat", "type", "jti"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError(str(exc)) from exc
    if payload.get("type") != TOKEN_TYPE_ACCESS:
        raise InvalidTokenError("not an access token")
    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise InvalidTokenError("bad subject") from exc
    return AccessClaims(
        user_id=user_id,
        role=str(payload.get("role", "")),
        jti=str(payload["jti"]),
        expires_at=datetime.fromtimestamp(payload["exp"], UTC),
        issued_at=datetime.fromtimestamp(payload["iat"], UTC).replace(tzinfo=None),
    )


def new_refresh_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_csrf_token() -> str:
    return secrets.token_urlsafe(24)


def csrf_matches(cookie_value: str | None, header_value: str | None) -> bool:
    if not cookie_value or not header_value:
        return False
    return hmac.compare_digest(cookie_value, header_value)
