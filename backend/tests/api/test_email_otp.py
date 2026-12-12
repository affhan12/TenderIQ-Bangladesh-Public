"""E-mail codes: account verification on registration and password reset (codes read from the outbox)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from app.core.config import get_settings

from .conftest import COMPANY_PASSWORD, register

NEW_PASSWORD = "BrandNewPass9"


def _latest_code(kind: str) -> str:
    outbox = Path(get_settings().storage_dir) / "outbox"
    files = sorted(outbox.glob(f"*{kind.replace('_', '-')}*.eml"))
    assert files, f"no {kind} e-mail in {outbox}"
    match = re.search(r"code is: (\d{6})", files[-1].read_text())
    assert match
    return match.group(1)


@pytest.fixture
def verifying(app):
    """Turn e-mail verification on (the other API tests run with it off)."""
    strict = get_settings().model_copy(update={"require_email_verification": True, "otp_resend_seconds": 0})
    app.dependency_overrides[get_settings] = lambda: strict
    yield strict
    app.dependency_overrides.pop(get_settings, None)


def test_registration_needs_the_emailed_code(verifying, make_client):
    api = make_client()
    user = register(api, email="verify@example.com")
    assert user["emailVerified"] is False
    blocked = api.get("/api/company/profile")
    assert blocked.status_code == 403 and blocked.json()["code"] == "email_not_verified"
    assert api.get("/api/auth/me").json()["emailVerified"] is False  # signed in, but limited

    code = _latest_code("verify_email")
    wrong = "000000" if code != "000000" else "111111"
    r = api.post("/api/auth/verify-email", json={"code": wrong})
    assert r.status_code == 422 and r.json()["code"] == "otp_wrong"
    assert api.post("/api/auth/verify-email", json={"code": "12ab"}).status_code == 422  # not 6 digits

    assert api.post("/api/auth/resend-verification").status_code == 200  # a new code cancels the old one
    new_code = _latest_code("verify_email")
    if new_code != code:
        assert api.post("/api/auth/verify-email", json={"code": code}).json()["code"] == "otp_wrong"  # the old code no longer works
    ok = api.post("/api/auth/verify-email", json={"code": new_code})
    assert ok.status_code == 200 and ok.json()["emailVerified"] is True
    assert api.get("/api/company/profile").status_code == 200
    assert api.post("/api/auth/resend-verification").json()["code"] == "already_verified"


def test_too_many_wrong_codes_lock_the_code(verifying, make_client):
    api = make_client()
    register(api, email="lock@example.com")
    code = _latest_code("verify_email")
    wrong = "000000" if code != "000000" else "111111"
    codes = [api.post("/api/auth/verify-email", json={"code": wrong}).json()["code"] for _ in range(5)]
    assert codes[-1] == "otp_locked"
    assert api.post("/api/auth/verify-email", json={"code": code}).json()["code"] == "otp_expired"


def test_forgot_and_reset_password(make_client):
    api = make_client()
    register(api, email="reset@example.com")
    anon = make_client()
    same = anon.post("/api/auth/forgot-password", json={"email": "nobody@example.com"}).json()["detail"]
    r = anon.post("/api/auth/forgot-password", json={"email": "Reset@Example.com"})
    assert r.status_code == 200 and r.json()["detail"] == same  # no hint whether the account exists
    code = _latest_code("reset_password")
    wrong = "000000" if code != "000000" else "111111"
    assert anon.post("/api/auth/reset-password", json={"email": "reset@example.com", "code": wrong, "newPassword": NEW_PASSWORD}).status_code == 422
    assert anon.post("/api/auth/reset-password", json={"email": "reset@example.com", "code": code, "newPassword": "short"}).status_code == 422
    ok = anon.post("/api/auth/reset-password", json={"email": "reset@example.com", "code": code, "newPassword": NEW_PASSWORD})
    assert ok.status_code == 200
    assert anon.post("/api/auth/reset-password", json={"email": "reset@example.com", "code": code, "newPassword": NEW_PASSWORD}).status_code == 422  # used once

    assert anon.post("/api/auth/login", json={"email": "reset@example.com", "password": COMPANY_PASSWORD}).status_code == 401
    assert anon.post("/api/auth/login", json={"email": "reset@example.com", "password": NEW_PASSWORD}).status_code == 200
    assert api.post("/api/auth/refresh").status_code == 401  # the old session was signed out
