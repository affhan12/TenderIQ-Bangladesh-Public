"""Company uploads the tender PDF, reviews the requirements itself, runs a self-reviewed check;
the administrator sees the request and the admin-reviewed set takes over once complete."""

from __future__ import annotations

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.workers.pdf_worker import run_one
from tests.helpers import make_text_pdf

from .conftest import register, tender_id
from .test_requirements_and_matching import PDF_LINES, _setup_company


def test_company_upload_self_review_and_check(imported, company_client, make_client, tmp_path):
    tid = tender_id(imported, "1400001")
    _setup_company(company_client)
    avail = company_client.get(f"/api/tenders/{tid}/eligibility/availability").json()
    assert not avail["available"] and avail["selfReviewPossible"]
    empty = company_client.get(f"/api/tenders/{tid}/self-review").json()
    assert empty["documentStatus"] is None and empty["items"] == [] and not empty["ready"]

    pdf = make_text_pdf(tmp_path / "notice.pdf", PDF_LINES)
    r = company_client.post(f"/api/tenders/{tid}/tender-pdf", files={"file": ("notice.pdf", pdf, "application/pdf")})
    assert r.status_code == 201, r.text
    assert company_client.post(f"/api/tenders/{tid}/tender-pdf", files={"file": ("notice.pdf", pdf, "application/pdf")}).status_code == 409  # still being read
    assert run_one(get_settings(), SessionLocal) is True

    review = company_client.get(f"/api/tenders/{tid}/self-review").json()
    assert review["documentStatus"] == "extracted" and review["requested"] and not review["ready"]
    items = {i["reqType"]: i for i in review["items"]}
    assert {"experience_years", "turnover", "trade_licence"} <= set(items)
    decisions = [{"requirementId": i["requirementId"], "decision": "approved"} for i in review["items"] if i["reqType"] in {"experience_years", "turnover"}]
    decisions += [{"requirementId": i["requirementId"], "decision": "rejected"} for i in review["items"] if i["reqType"] not in {"experience_years", "turnover"}]
    saved = company_client.put(f"/api/tenders/{tid}/self-review", json={"items": decisions}).json()
    assert saved["ready"]

    avail = company_client.get(f"/api/tenders/{tid}/eligibility/availability").json()
    assert (avail["available"], avail["basis"]) == (True, "self")
    res = company_client.post(f"/api/tenders/{tid}/eligibility").json()
    assert res["basis"] == "self" and "not verified by an administrator" in res["summary"]
    assert {c["requirementLabel"] for c in res["checks"]} == {items["experience_years"]["label"], items["turnover"]["label"]}

    # another company sees none of this company's decisions
    other = make_client()
    register(other, email="other@example.com", name="Other Co Ltd")
    other_review = other.get(f"/api/tenders/{tid}/self-review").json()
    assert all(i["decision"] is None for i in other_review["items"]) and not other_review["requested"]
    assert not other.get(f"/api/tenders/{tid}/eligibility/availability").json()["available"]

    # the administrator sees the request; after the admin completes the set the admin basis wins
    requests = imported.get("/api/admin/review-requests").json()
    assert [(q["tender"]["egpTenderId"], q["requests"], q["hasDocument"]) for q in requests] == [("1400001", 1, True)]
    for req in imported.get(f"/api/admin/tenders/{tid}/requirements").json():
        imported.patch(f"/api/admin/requirements/{req['id']}", json={"reviewStatus": "approved"})
    assert imported.post(f"/api/admin/tenders/{tid}/requirements/complete").status_code == 200
    assert imported.get("/api/admin/review-requests").json() == []
    assert company_client.get(f"/api/tenders/{tid}/eligibility/availability").json()["basis"] == "admin"
    assert company_client.post(f"/api/tenders/{tid}/eligibility").json()["basis"] == "admin"


def test_money_requirement_needs_a_value_and_request_without_pdf(imported, company_client, tmp_path):
    tid = tender_id(imported, "1400002")
    r = company_client.post(f"/api/tenders/{tid}/review-request")
    assert r.status_code == 200 and r.json()["requested"]
    assert company_client.post(f"/api/tenders/{tid}/review-request").json()["requested"]  # idempotent
    requests = imported.get("/api/admin/review-requests").json()
    assert [(q["tender"]["egpTenderId"], q["hasDocument"]) for q in requests] == [("1400002", False)]

    pdf = make_text_pdf(tmp_path / "n.pdf", ["Qualification criteria", "The Tenderer shall have liquid assets as stated in the tender data sheet."])
    company_client.post(f"/api/tenders/{tid}/tender-pdf", files={"file": ("n.pdf", pdf, "application/pdf")})
    run_one(get_settings(), SessionLocal)
    items = company_client.get(f"/api/tenders/{tid}/self-review").json()["items"]
    money = [i for i in items if i["needsValue"]]
    if money:  # extraction found a money requirement without an amount
        rid = money[0]["requirementId"]
        bad = company_client.put(f"/api/tenders/{tid}/self-review", json={"items": [{"requirementId": rid, "decision": "approved"}]})
        assert bad.status_code == 422
        ok = company_client.put(f"/api/tenders/{tid}/self-review", json={"items": [{"requirementId": rid, "decision": "approved", "valueNum": 5000000}]})
        assert ok.status_code == 200
    closed = tender_id(imported, "1400004")
    assert company_client.post(f"/api/tenders/{closed}/review-request").status_code == 409
