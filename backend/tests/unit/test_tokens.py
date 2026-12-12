from datetime import timedelta

import pytest

from app.core.tokens import (
    InvalidTokenError,
    create_access_token,
    csrf_matches,
    decode_access_token,
    hash_token,
    new_refresh_token,
)

SECRET = "x" * 48


def test_access_token_roundtrip_and_tamper_detection():
    token, _ = create_access_token(7, "admin", SECRET, timedelta(minutes=5))
    claims = decode_access_token(token, SECRET)
    assert claims.user_id == 7 and claims.role == "admin"
    with pytest.raises(InvalidTokenError):
        decode_access_token(token, "y" * 48)
    with pytest.raises(InvalidTokenError):
        decode_access_token(token[:-2] + "aa", SECRET)


def test_expired_token_rejected():
    token, _ = create_access_token(1, "company_user", SECRET, timedelta(seconds=-5))
    with pytest.raises(InvalidTokenError):
        decode_access_token(token, SECRET)


def test_refresh_token_is_random_and_only_hash_is_stored():
    a, b = new_refresh_token(), new_refresh_token()
    assert a != b and len(a) >= 40
    assert hash_token(a) != a and len(hash_token(a)) == 64


def test_csrf_comparison():
    assert csrf_matches("abc", "abc")
    assert not csrf_matches("abc", "abd")
    assert not csrf_matches(None, "abc")
