"""Unit tests for API-facing pieces that do not need FastAPI/SQLAlchemy installed."""

from __future__ import annotations

import asyncio
import io
from datetime import datetime
from types import SimpleNamespace

import pytest
from pydantic import ValidationError
from starlette.responses import PlainTextResponse

from app.api.csrf import CSRFMiddleware
from app.schemas.admin import RequirementUpdate, TenderDomainUpdate
from app.schemas.company import CompanyCredentialIn, CompanyFinancialIn, CompanyProjectIn
from app.schemas.tender import TenderDomainOut, TenderOut
from app.services.storage import FileTooLargeError, LocalPrivateStorage


def test_tender_out_is_camelcase_with_string_ids_and_utc_z():
    t = TenderOut(
        id=42,
        egp_tender_id="1400001",
        title="ERP",
        organization="Bank",
        procurement_method="NCT, OTM",
        tender_type="Goods",
        portal_category="Software - Goods",
        published_at=datetime(2026, 11, 1, 4, 0),
        closing_at=datetime(2027, 12, 20, 7, 0),
        status="open",
        requirement_set_status="no_document",
        domains=[TenderDomainOut(domain="Software", source="portal")],
    )
    data = t.model_dump(by_alias=True, mode="json")
    assert data["id"] == "42" and data["egpTenderId"] == "1400001"
    assert data["closingAt"] == "2027-12-20T07:00:00Z"
    assert "requirementSetStatus" in data and "requirement_set_status" not in data


def test_input_validation_rules():
    with pytest.raises(ValidationError):
        CompanyFinancialIn.model_validate({"fiscalYear": "2024-26", "turnoverBdt": 1, "liquidAssetsBdt": 1})
    assert CompanyFinancialIn.model_validate({"fiscalYear": "2024-25", "turnoverBdt": 1, "liquidAssetsBdt": 1}).fiscal_year == "2024-25"
    with pytest.raises(ValidationError):
        CompanyProjectIn.model_validate({"title": "X project", "domainId": "Space", "contractValueBdt": 10, "endDate": "2025-01-01"})
    with pytest.raises(ValidationError):
        CompanyCredentialIn.model_validate({"credentialType": "trade_licence", "name": "TL", "issueDate": "2025-01-01", "expiryDate": "2024-01-01"})
    with pytest.raises(ValidationError):
        TenderDomainUpdate.model_validate({"domain": "Space"})
    with pytest.raises(ValidationError):
        RequirementUpdate.model_validate({"reviewStatus": "auto_approved"})
    assert "value_num" in RequirementUpdate.model_validate({"reviewStatus": "approved", "valueNum": None}).model_fields_set


def test_private_storage_limits_hashes_and_blocks_traversal(tmp_path):
    store = LocalPrivateStorage(tmp_path / "private")
    saved = store.save_stream(io.BytesIO(b"%PDF-1.4 hello"), "../../etc/company_documents/1", ".pdf", 1024)
    path = store.path_for(saved.key)
    assert path.is_file() and (tmp_path / "private") in path.parents
    assert saved.size_bytes == 14 and len(saved.sha256) == 64 and saved.head.startswith(b"%PDF")
    assert oct(path.stat().st_mode & 0o777) == "0o600"
    with pytest.raises(FileTooLargeError):
        store.save_stream(io.BytesIO(b"x" * 2048), "f", ".pdf", 1024)
    assert not list((tmp_path / "private" / "f").glob("*"))  # partial file removed
    with pytest.raises(ValueError):
        store.path_for("../../outside.txt")
    store.delete(saved.key)
    assert not path.exists()


SETTINGS = SimpleNamespace(access_cookie_name="tiq_access", refresh_cookie_name="tiq_refresh", csrf_cookie_name="tiq_csrf", csrf_header_name="X-CSRF-Token")


async def _ok(scope, receive, send):
    await PlainTextResponse("ok")(scope, receive, send)


def _call(method: str, path: str, cookies: str = "", header: str | None = None) -> int:
    headers = [(b"cookie", cookies.encode())] if cookies else []
    if header is not None:
        headers.append((b"x-csrf-token", header.encode()))
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": headers,
        "http_version": "1.1",
        "scheme": "http",
        "server": ("t", 80),
        "client": ("c", 1),
        "root_path": "",
    }
    status = {}

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(msg):
        if msg["type"] == "http.response.start":
            status["code"] = msg["status"]

    asyncio.run(CSRFMiddleware(_ok, SETTINGS)(scope, receive, send))
    return status["code"]


def test_csrf_double_submit():
    session = "tiq_access=a; tiq_csrf=tok123"
    assert _call("GET", "/api/tenders", session) == 200
    assert _call("POST", "/api/tracked-tenders", session) == 403
    assert _call("POST", "/api/tracked-tenders", session, header="wrong") == 403
    assert _call("POST", "/api/tracked-tenders", session, header="tok123") == 200
    assert _call("POST", "/api/auth/login", session) == 200  # exempt
    assert _call("DELETE", "/api/company/files/1", "tiq_refresh=r", header="") == 403
    assert _call("POST", "/api/tracked-tenders") == 200  # no session cookies: auth layer rejects it instead
