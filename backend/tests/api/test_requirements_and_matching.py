"""PDF upload → worker extraction → admin review → preliminary matching, end to end."""

from __future__ import annotations

import pytest

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.workers.pdf_worker import run_one
from tests.helpers import make_text_pdf

from .conftest import tender_id

PDF_LINES = [
    "Qualification criteria",
    "1. The Tenderer shall have a minimum of 5 (five) years of general experience in software development.",
    "2. Minimum average annual turnover of Tk. 2.00 crore in the last 3 years.",
    "3. The Tenderer shall have a valid trade licence.",
]


def _upload_and_extract(api, tid, tmp_path):
    pdf = make_text_pdf(tmp_path / "tender.pdf", PDF_LINES)
    r = api.post(f"/api/admin/tenders/{tid}/documents", files={"file": ("tender.pdf", pdf, "application/pdf")})
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "uploaded" and r.json()["jobId"]
    assert "storage" not in str(r.json()).lower()
    assert run_one(get_settings(), SessionLocal) is True
    assert run_one(get_settings(), SessionLocal) is False  # queue empty
    docs = api.get(f"/api/admin/tenders/{tid}/documents").json()
    assert docs[0]["status"] == "extracted"
    return api.get(f"/api/admin/tenders/{tid}/requirements").json()


def test_pdf_upload_rejects_non_pdf(imported):
    tid = tender_id(imported, "1400001")
    r = imported.post(f"/api/admin/tenders/{tid}/documents", files={"file": ("x.pdf", b"MZ not a pdf", "application/pdf")})
    assert r.status_code == 422


def test_extraction_only_proposes_and_review_completes(imported, tmp_path):
    tid = tender_id(imported, "1400001")
    reqs = _upload_and_extract(imported, tid, tmp_path)
    types = {r["reqType"] for r in reqs}
    assert {"experience_years", "turnover", "trade_licence"} <= types
    assert all(r["reviewStatus"] == "proposed" for r in reqs)  # nothing auto-approved
    assert all(r["sourcePage"] == 1 and r["sourceText"] for r in reqs)  # page evidence
    queue = imported.get("/api/admin/requirement-reviews").json()
    assert queue[0]["requirementSetStatus"] == "pending_review"

    r = imported.post(f"/api/admin/tenders/{tid}/requirements/complete")
    assert r.status_code == 409 and r.json()["code"] == "proposed_remaining"

    for req in reqs:
        if req["reqType"] == "turnover":
            r = imported.patch(f"/api/admin/requirements/{req['id']}", json={"reviewStatus": "approved", "valueNum": 25000000})
            assert r.json()["reviewStatus"] == "edited"  # approval with changes is recorded as edited
        elif req["reqType"] in {"experience_years", "trade_licence"}:
            assert imported.patch(f"/api/admin/requirements/{req['id']}", json={"reviewStatus": "approved"}).status_code == 200
        else:
            imported.patch(f"/api/admin/requirements/{req['id']}", json={"reviewStatus": "rejected"})
    r = imported.post(f"/api/admin/tenders/{tid}/requirements/complete")
    assert r.status_code == 200 and r.json()["requirementSetStatus"] == "complete"


def _setup_company(api, *, years=2015, turnover=30_000_000):
    r = api.put(
        "/api/company/profile", json={"legalName": "Acme Software Ltd", "companyType": "Private Limited Company", "district": "Dhaka", "yearEstablished": years, "domains": ["Software", "IT Services"]}
    )
    assert r.status_code == 200, r.text
    for fy in ("2022-23", "2023-24", "2024-25"):
        assert api.post("/api/company/financials", json={"fiscalYear": fy, "turnoverBdt": turnover, "liquidAssetsBdt": 5_000_000}).status_code == 201


@pytest.fixture
def reviewed(imported, tmp_path):
    tid = tender_id(imported, "1400001")
    for req in _upload_and_extract(imported, tid, tmp_path):
        imported.patch(f"/api/admin/requirements/{req['id']}", json={"reviewStatus": "approved"})
    assert imported.post(f"/api/admin/tenders/{tid}/requirements/complete").status_code == 200
    return tid


def test_matching_availability_rules(imported, company_client):
    construction = tender_id(imported, "1400003")  # in scope since every domain is matched (2026-12-06)
    a = company_client.get(f"/api/tenders/{construction}/eligibility/availability").json()
    assert (a["available"], a["reason"], a["basis"], a["selfReviewPossible"]) == (False, "requirements_not_reviewed", None, True)
    it = tender_id(imported, "1400002")
    assert company_client.get(f"/api/tenders/{it}/eligibility/availability").json()["reason"] == "requirements_not_reviewed"
    assert company_client.post(f"/api/tenders/{it}/eligibility").status_code in (409, 422)


def test_missing_data_is_missing_not_fail(reviewed, company_client):
    r = company_client.post(f"/api/tenders/{reviewed}/eligibility")
    assert r.status_code == 200, r.text
    res = r.json()
    outcomes = {c["outcome"] for c in res["checks"]}
    assert "fail" not in outcomes and "missing" in outcomes
    assert res["label"] == "possibly_relevant" and res["preliminary"] is True
    assert "does not guarantee" in res["disclaimer"]


def test_self_reported_is_unverified_and_proof_is_not_claimed_verified(reviewed, company_client, tmp_path):
    _setup_company(company_client)
    res = company_client.post(f"/api/tenders/{reviewed}/eligibility").json()
    by_type = {c["requirementLabel"]: c for c in res["checks"]}
    assert all(c["outcome"] in {"unverified", "missing", "pass"} for c in res["checks"])
    pdf = make_text_pdf(tmp_path / "fs.pdf", ["Audited financial statement"])
    up = company_client.post("/api/company/files", files={"file": ("fs.pdf", pdf, "application/pdf")}, data={"file_purpose": "financial_statement"})
    assert up.status_code == 201, up.text
    res2 = company_client.post(f"/api/tenders/{reviewed}/eligibility").json()
    turnover = next(c for c in res2["checks"] if "turnover" in c["requirementLabel"].lower())
    assert turnover["outcome"] == "pass" and turnover["evidenceQuality"] == "proof_uploaded"
    assert "not independently verified" in turnover["explanation"].lower()
    assert turnover["evidenceRef"]
    assert by_type  # explanations present for every check
    assert all(c["explanation"] for c in res2["checks"])
    results = company_client.get("/api/match-results").json()
    assert len(results) == 1 and results[0]["id"] == res2["id"]  # latest result per tender
    assert len(company_client.get(f"/api/match-results/{reviewed}/history").json()) == 2


def test_failing_requirement_gives_not_eligible(reviewed, company_client):
    _setup_company(company_client, years=2024, turnover=1_000_000)
    res = company_client.post(f"/api/tenders/{reviewed}/eligibility").json()
    assert res["label"] == "not_eligible"
    assert any(c["outcome"] == "fail" and c["mandatory"] for c in res["checks"])
