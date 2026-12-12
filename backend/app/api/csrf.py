"""Double-submit CSRF protection for cookie-authenticated requests.

Every unsafe request (POST/PUT/PATCH/DELETE) under ``/api`` must send an
``X-CSRF-Token`` header equal to the ``tiq_csrf`` cookie. Login and registration are
exempt because no session exists yet; they are additionally protected by SameSite
cookies and CORS. The check is skipped when a request carries no session cookies at
all (it then fails authentication anyway).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.tokens import csrf_matches

if TYPE_CHECKING:
    from app.core.config import Settings

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
EXEMPT_PATHS = frozenset({"/api/auth/login", "/api/auth/register", "/api/auth/forgot-password", "/api/auth/reset-password"})


class CSRFMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, settings: Settings) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self.settings = settings

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        s = self.settings
        if request.method not in SAFE_METHODS and request.url.path.startswith("/api/") and request.url.path not in EXEMPT_PATHS:
            has_session = s.access_cookie_name in request.cookies or s.refresh_cookie_name in request.cookies
            if has_session and not csrf_matches(request.cookies.get(s.csrf_cookie_name), request.headers.get(s.csrf_header_name)):
                return JSONResponse(status_code=403, content={"detail": "Security check failed. Refresh the page and try again.", "code": "csrf_failed"})
        return await call_next(request)
