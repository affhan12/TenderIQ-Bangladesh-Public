"""Polite HTTP client for the public e-GP tender search (standard library only).

* Same request as the research notebook: ``POST /TenderDetailsServlet`` with ``funName=AllTenders``.
* At least ``delay_seconds`` between requests, a descriptive User-Agent, a timeout and a small
  number of retries with growing waits. TLS certificates are always verified.
* The default address is ``https://eprocure.gov.bd`` (without "www"): on the development Mac the
  system resolver could not resolve ``www.eprocure.gov.bd`` although both names point to the same
  server.
"""

from __future__ import annotations

import http.cookiejar
import logging
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://eprocure.gov.bd"
SEARCH_PATH = "/resources/common/StdTenderSearch.jsp?h=t"
API_PATH = "/TenderDetailsServlet"
USER_AGENT = "TenderIQ-Bangladesh/1.0 (university research project; daily collection of public tender notices)"


class EgpFetchError(RuntimeError):
    """The portal could not be reached or returned an error after all retries."""


def _ssl_context() -> ssl.SSLContext:
    try:  # certifi is optional; it fixes missing CA bundles of python.org installs on macOS
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


class EgpClient:
    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        delay_seconds: float = 3.0,
        timeout_seconds: float = 30.0,
        retries: int = 2,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.delay_seconds = max(0.0, delay_seconds)
        self.timeout_seconds = timeout_seconds
        self.retries = max(0, retries)
        self._sleep = sleep
        self._clock = clock
        self._last_request: float | None = None
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
            urllib.request.HTTPSHandler(context=_ssl_context()),
        )
        self._session_open = False
        self.requests_made = 0

    @property
    def search_url(self) -> str:
        return self.base_url + SEARCH_PATH

    def _wait_turn(self) -> None:
        if self._last_request is not None:
            remaining = self.delay_seconds - (self._clock() - self._last_request)
            if remaining > 0:
                self._sleep(remaining)
        self._last_request = self._clock()

    def _request(self, req: urllib.request.Request) -> str:
        last_error: Exception | None = None
        for attempt in range(self.retries + 1):
            self._wait_turn()
            self.requests_made += 1
            try:
                with self._opener.open(req, timeout=self.timeout_seconds) as response:
                    return response.read().decode("utf-8", errors="replace")
            except urllib.error.HTTPError as exc:
                last_error = exc
                if exc.code < 500 and exc.code != 429:
                    break  # client errors are not retried
            except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
                last_error = exc
            logger.warning("e-GP request failed", extra={"attempt": attempt + 1, "error": str(last_error)})
            if attempt < self.retries:
                self._sleep(self.delay_seconds * (2**attempt) * 5)
        raise EgpFetchError(f"e-GP request failed: {last_error}") from last_error

    def open_session(self) -> None:
        """Load the public search page once (the portal sets a session cookie)."""
        req = urllib.request.Request(self.search_url, headers={"User-Agent": USER_AGENT})
        self._request(req)
        self._session_open = True

    def fetch_page(self, page: int, size: int = 50, keyword: str = "") -> str:
        """HTML rows of one result page, newest first."""
        if not self._session_open:
            self.open_session()
        data = urllib.parse.urlencode(
            {"funName": "AllTenders", "keyword": keyword, "pageNo": str(page), "size": str(size), "homeWSearch": "homeWSearch", "approve": "false", "h": "t"}
        ).encode()
        req = urllib.request.Request(
            self.base_url + API_PATH,
            data=data,
            method="POST",
            headers={"User-Agent": USER_AGENT, "Referer": self.search_url, "X-Requested-With": "XMLHttpRequest"},
        )
        return self._request(req)
