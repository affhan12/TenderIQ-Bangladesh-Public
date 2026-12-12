"""Setting and clearing the session cookies.

* ``tiq_access``  – short-lived JWT, HttpOnly, path ``/``.
* ``tiq_refresh`` – opaque refresh token, HttpOnly, path ``/api/auth`` only.
* ``tiq_csrf``    – random CSRF token readable by JavaScript; the frontend echoes it in
  the ``X-CSRF-Token`` header on unsafe requests (double-submit pattern).
"""

from __future__ import annotations

from fastapi import Response

from app.core.config import Settings
from app.domain.dates import utcnow
from app.services.auth_service import IssuedSession

REFRESH_PATH = "/api/auth"


def set_session_cookies(response: Response, session: IssuedSession, settings: Settings) -> None:
    common = {"secure": settings.cookie_secure, "samesite": settings.cookie_samesite, "domain": settings.cookie_domain}
    access_age = max(1, int((session.access_expires - utcnow()).total_seconds()))
    refresh_age = max(1, int((session.refresh_expires - utcnow()).total_seconds()))
    response.set_cookie(settings.access_cookie_name, session.access_token, max_age=access_age, httponly=True, path="/", **common)
    response.set_cookie(settings.refresh_cookie_name, session.refresh_token, max_age=refresh_age, httponly=True, path=REFRESH_PATH, **common)
    response.set_cookie(settings.csrf_cookie_name, session.csrf_token, max_age=refresh_age, httponly=False, path="/", **common)


def clear_session_cookies(response: Response, settings: Settings) -> None:
    common = {"secure": settings.cookie_secure, "samesite": settings.cookie_samesite, "domain": settings.cookie_domain}
    response.delete_cookie(settings.access_cookie_name, path="/", httponly=True, **common)
    response.delete_cookie(settings.refresh_cookie_name, path=REFRESH_PATH, httponly=True, **common)
    response.delete_cookie(settings.csrf_cookie_name, path="/", **common)
