"""Company verification: the administrator approves the trade licence and TIN before a company can
check eligibility or track tenders."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.config import get_settings
from tests.helpers import make_text_pdf

from .conftest import tender_id


@pytest.fixture
def verifying_companies(app):
    strict = get_settings().model_copy(update={"require_company_verification": True})
    app.dependency_overrides[get_settings] = lambda: strict
    yield strict
    app.dependency_overrides.pop(get_settings, None)


def _upload(api, tmp_path, purpose: str, name: str) -> dict:
    pdf = make_text_pdf(tmp_path / name, [purpose.replace("_", " ")])
    r = api.post("/api/company/files", files={"file": (name, pdf, "application/pdf")}, data={"file_purpose": purpose})
    assert r.status_code == 201, r.text
    return r.json()


def _row(admin, legal_name="Acme Software Ltd"):
    return next(r for r in admin.get("/api/admin/company-verification").json() if r["legalName"] == legal_name)


def _latest_mail() -> str:
    files = sorted((Path(get_settings().storage_dir) / "outbox").glob("*verification*.eml"))
    return files[-1].read_text() if files else ""


def test_unverified_company_can_browse_but_not_act(verifying_companies, imported, company_client):
    tid = tender_id(imported, "1400001")
    profile = company_client.get("/api/company/profile").json()
    assert profile["verification"]["status"] == "unverified"
    assert [r["state"] for r in profile["verification"]["required"]] == ["missing", "missing"]
    assert company_client.get("/api/tenders").status_code == 200  # browsing works
    avail = company_client.get(f"/api/tenders/{tid}/eligibility/availability").json()
    assert avail["reason"] == "company_not_verified" and not avail["selfReviewPossible"]
    for r in (
        company_client.post(f"/api/tenders/{tid}/eligibility"),
        company_client.post("/api/tracked-tenders", json={"tenderId": tid}),
        company_client.post(f"/api/tenders/{tid}/review-request"),
    ):
        assert r.status_code == 403 and r.json()["code"] == "company_not_verified"


def test_admin_reviews_documents_until_verified(verifying_companies, imported, company_client, tmp_path):
    tid = tender_id(imported, "1400001")
    _upload(company_client, tmp_path, "trade_licence", "licence.pdf")
    tin = _upload(company_client, tmp_path, "tax_certificate", "tin.pdf")
    assert tin["reviewStatus"] == "pending"
    assert company_client.get("/api/company/profile").json()["verification"]["status"] == "pending"

    row = _row(imported)
    assert row["verification"]["status"] == "pending" and {d["filePurpose"] for d in row["documents"]} == {"trade_licence", "tax_certificate"}
    docs = {d["filePurpose"]: d["id"] for d in row["documents"]}
    dl = imported.get(f"/api/admin/company-documents/{docs['trade_licence']}/download")
    assert dl.status_code == 200 and dl.content.startswith(b"%PDF")
    assert company_client.get("/api/admin/company-verification").status_code == 403

    r = imported.post(f"/api/admin/company-documents/{docs['tax_certificate']}/review", json={"decision": "rejected"})
    assert r.status_code == 422 and r.json()["code"] == "note_required"
    r = imported.post(f"/api/admin/company-documents/{docs['tax_certificate']}/review", json={"decision": "rejected", "note": "The TIN number is not readable."})
    assert r.json()["verification"]["status"] == "rejected"
    v = company_client.get("/api/company/profile").json()["verification"]
    assert v["status"] == "rejected" and v["required"][1]["note"] == "The TIN number is not readable."
    assert "not accepted" in _latest_mail() or "not readable" in _latest_mail()

    imported.post(f"/api/admin/company-documents/{docs['trade_licence']}/review", json={"decision": "approved"})
    new_tin = _upload(company_client, tmp_path, "tax_certificate", "tin2.pdf")
    assert company_client.get("/api/company/profile").json()["verification"]["status"] == "pending"  # the newest copy counts
    r = imported.post(f"/api/admin/company-documents/{new_tin['id']}/review", json={"decision": "approved"})
    assert r.json()["verification"]["status"] == "verified"
    assert "verified" in _latest_mail()

    assert company_client.post("/api/tracked-tenders", json={"tenderId": tid}).status_code == 201
    assert company_client.get(f"/api/tenders/{tid}/eligibility/availability").json()["reason"] == "requirements_not_reviewed"
    files = {f["id"]: f for f in company_client.get("/api/company/files").json()}
    assert files[new_tin["id"]]["reviewStatus"] == "approved" and files[tin["id"]]["reviewNote"] == "The TIN number is not readable."
