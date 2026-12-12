from datetime import timedelta

from sqlalchemy import select

from app.domain.dates import utcnow
from app.models import Tender
from tests.helpers import make_text_pdf

from .conftest import tender_id


def _items(body):
    return {i["key"]: i for i in body["items"]}


def test_checklist_auto_items_follow_profile_documents_and_eligibility(imported, company_client, tmp_path):
    tid = tender_id(imported, "1400001")
    body = company_client.get(f"/api/tenders/{tid}/bid-checklist").json()
    items = _items(body)
    assert body["trackingId"] is None and body["hoursLeft"] > 0
    assert list(items)[:3] == ["profile", "documents", "eligibility"]
    assert items["profile"]["auto"] and not items["profile"]["done"] and "Past projects" in items["profile"]["detail"]
    # no reviewed credential requirement -> the usual three documents are asked for
    assert "Trade licence" in items["documents"]["label"] and "Trade licence" in items["documents"]["detail"]
    assert not items["eligibility"]["done"] and items["eligibility"]["detail"]  # requirements not reviewed yet
    assert [k for k, i in items.items() if not i["auto"]] == ["egp_registered", "document_read", "document_fee_paid", "security_ready", "offer_submitted"]
    assert (body["done"], body["total"]) == (0, 8)

    pdf = make_text_pdf(tmp_path / "t.pdf", ["Trade licence"])
    company_client.post("/api/company/files", files={"file": ("licence.pdf", pdf, "application/pdf")}, data={"file_purpose": "trade_licence"})
    detail = _items(company_client.get(f"/api/tenders/{tid}/bid-checklist").json())["documents"]["detail"]
    assert "Trade licence" not in detail and "VAT registration" in detail


def test_ticking_steps_tracks_the_tender_and_submitted_sets_status(imported, company_client, make_client):
    tid = tender_id(imported, "1400002")
    r = company_client.put(f"/api/tenders/{tid}/bid-checklist", json={"done": ["document_read", "egp_registered"]})
    assert r.status_code == 200
    body = r.json()
    assert body["trackingStatus"] == "preparing" and body["trackingId"]
    assert _items(body)["egp_registered"]["done"] and not _items(body)["security_ready"]["done"]
    tracked = company_client.get("/api/tracked-tenders").json()
    assert [t["status"] for t in tracked] == ["preparing"]

    body = company_client.put(f"/api/tenders/{tid}/bid-checklist", json={"done": ["egp_registered", "offer_submitted"]}).json()
    assert body["trackingStatus"] == "submitted"
    assert company_client.put(f"/api/tenders/{tid}/bid-checklist", json={"done": ["hack"]}).status_code == 422

    other = make_client()
    from .conftest import register

    register(other, email="other@example.com", name="Other Co Ltd")
    assert other.get(f"/api/tenders/{tid}/bid-checklist").json()["trackingId"] is None  # per company


def test_dashboard_deadline_alerts_for_tracked_tenders_closing_soon(imported, company_client, db):
    soon, later = tender_id(imported, "1400001"), tender_id(imported, "1400002")
    for tid in (soon, later):
        company_client.post("/api/tracked-tenders", json={"tenderId": tid})
    tender = db.scalar(select(Tender).where(Tender.egp_tender_id == "1400001"))
    tender.closing_at = utcnow() + timedelta(hours=30)
    db.commit()
    alerts = company_client.get("/api/dashboard/company").json()["deadlineAlerts"]
    assert [a["tender"]["egpTenderId"] for a in alerts] == ["1400001"]
    assert 28 <= alerts[0]["hoursLeft"] <= 30 and alerts[0]["status"] == "saved"
    item = alerts[0]["trackingId"]
    company_client.patch(f"/api/tracked-tenders/{item}", json={"status": "submitted"})
    assert company_client.get("/api/dashboard/company").json()["deadlineAlerts"] == []  # submitted: no reminder
