"""The e-GP client waits between requests, retries server errors and never retries client errors.
No network access: the opener is replaced by a fake."""

import io
import urllib.error
import urllib.parse

import pytest

from app.scraping.egp_client import EgpClient, EgpFetchError


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.sleeps: list[float] = []

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


class FakeOpener:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []

    def open(self, req, timeout):
        self.requests.append(req)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return io.BytesIO(item.encode())


def _client(responses, **kw):
    clock = FakeClock()
    client = EgpClient(delay_seconds=3.0, sleep=clock.sleep, clock=clock.time, **kw)
    client._opener = FakeOpener(responses)
    return client, clock


def test_requests_are_spaced_and_use_the_notebook_payload():
    client, clock = _client(["<html>search</html>", "<tr>page1</tr>", "<tr>page2</tr>"])
    assert client.fetch_page(1, 50) == "<tr>page1</tr>"
    assert client.fetch_page(2, 50) == "<tr>page2</tr>"
    assert client.requests_made == 3
    assert clock.sleeps == [3.0, 3.0]  # search page, then two spaced POSTs
    post = client._opener.requests[1]
    assert post.full_url == "https://eprocure.gov.bd/TenderDetailsServlet"
    form = urllib.parse.parse_qs(post.data.decode(), keep_blank_values=True)
    assert form["funName"] == ["AllTenders"] and form["keyword"] == [""] and form["pageNo"] == ["1"] and form["size"] == ["50"]
    assert "TenderIQ" in post.get_header("User-agent")


def test_server_errors_are_retried_then_reported():
    err = urllib.error.HTTPError("u", 503, "busy", {}, None)
    client, _ = _client(["search", err, err, err], retries=2)
    with pytest.raises(EgpFetchError):
        client.fetch_page(1)
    assert client.requests_made == 4  # search + 3 attempts


def test_client_errors_are_not_retried():
    client, _ = _client(["search", urllib.error.HTTPError("u", 404, "missing", {}, None)], retries=2)
    with pytest.raises(EgpFetchError):
        client.fetch_page(1)
    assert client.requests_made == 2


def test_network_error_then_success():
    client, _ = _client(["search", urllib.error.URLError("dns"), "<tr>ok</tr>"], retries=2)
    assert client.fetch_page(1) == "<tr>ok</tr>"
