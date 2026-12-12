from datetime import timedelta

from sqlalchemy import select

from app.core.config import get_settings
from app.domain.dates import utcnow
from app.models import Company, Tender
from app.services import notification_service

from .conftest import tender_id

PROFILE = {"legalName": "Acme Software Ltd", "companyType": "Private Limited Company", "district": "Dhaka", "yearEstablished": 2015, "domains": ["Software", "IT Services"]}


def _company(db) -> Company:
    db.expire_all()
    return db.scalar(select(Company).where(Company.legal_name == "Acme Software Ltd"))


def test_recommendations_rank_open_tenders_in_company_domains_with_reasons(imported, company_client):
    assert company_client.get("/api/recommendations").json() == []  # no domains yet
    company_client.put("/api/company/profile", json=PROFILE)
    recs = company_client.get("/api/recommendations").json()
    assert {r["tender"]["egpTenderId"] for r in recs} == {"1400001", "1400002"}  # construction and closed tenders left out
    assert all(r["reasons"][0].startswith("In your domain") for r in recs)
    assert [r["score"] for r in recs] == sorted((r["score"] for r in recs), reverse=True)

    item = company_client.post("/api/tracked-tenders", json={"tenderId": tender_id(imported, "1400002")}).json()["id"]
    company_client.patch(f"/api/tracked-tenders/{item}", json={"status": "submitted"})
    dash = company_client.get("/api/dashboard/company").json()
    assert [r["tender"]["egpTenderId"] for r in dash["recommendations"]] == ["1400001"]  # submitted ones are not recommended again


def test_new_tender_alert_counts_until_marked_seen(imported, company_client, db):
    company_client.put("/api/company/profile", json=PROFILE)
    company = _company(db)
    company.new_tenders_seen_at = utcnow() - timedelta(days=1)
    db.commit()
    new = company_client.get("/api/dashboard/company").json()["newTenders"]
    assert new["count"] == 2 and {t["egpTenderId"] for t in new["items"]} == {"1400001", "1400002"}
    assert company_client.post("/api/dashboard/company/new-tenders/seen").status_code == 204
    assert company_client.get("/api/dashboard/company").json()["newTenders"]["count"] == 0


def test_email_digest_writes_outbox_once_and_respects_opt_out(imported, company_client, db, tmp_path):
    settings = get_settings().model_copy(update={"storage_dir": tmp_path, "smtp_host": None})
    company_client.put("/api/company/profile", json=PROFILE)

    preview = notification_service.run(db, settings, dry_run=True)
    assert (preview.emails, preview.delivery) == (1, "outbox") and not (tmp_path / "outbox").exists()
    first = notification_service.run(db, settings)
    assert first.emails == 1 and first.outbox == str(tmp_path / "outbox")
    files = list((tmp_path / "outbox").glob("*.eml"))
    assert len(files) == 1 and b"new open tender(s) in your business domains" in files[0].read_bytes()
    assert notification_service.run(db, settings).emails == 0  # nothing new since the last digest

    company_client.post("/api/tracked-tenders", json={"tenderId": tender_id(imported, "1400001")})
    tender = db.scalar(select(Tender).where(Tender.egp_tender_id == "1400001"))
    tender.closing_at = utcnow() + timedelta(hours=30)
    db.commit()
    assert notification_service.run(db, settings).deadline_reminders == 1
    assert notification_service.run(db, settings).deadline_reminders == 0  # one reminder per tender

    assert company_client.get("/api/company/notifications").json() == {"emailNotifications": True}
    assert company_client.put("/api/company/notifications", json={"emailNotifications": False}).json() == {"emailNotifications": False}
    db.expire_all()
    assert notification_service.run(db, settings, dry_run=True).companies_checked == 0


def test_label_audit_is_blind_and_measures_agreement(imported, company_client):
    items = imported.get("/api/admin/label-audit/next", params={"source": "any", "count": 10}).json()
    assert len(items) == 4 and "domains" not in items[0]  # the system's labels are not shown
    ids = {i["egpTenderId"]: i["tenderId"] for i in items}
    assert imported.post("/api/admin/label-audit", json={"tenderId": ids["1400001"], "domains": ["Software"]}).status_code == 204
    assert imported.post("/api/admin/label-audit", json={"tenderId": ids["1400003"], "domains": ["Construction & Civil Works"]}).status_code == 204
    assert imported.post("/api/admin/label-audit", json={"tenderId": ids["1400002"], "domains": ["Nonsense"]}).status_code == 422

    s = imported.get("/api/admin/label-audit/summary").json()
    assert s["audited"] == 2 and s["noneFits"] == 0
    portal = next(x for x in s["bySource"] if x["source"] == "portal")
    assert (portal["audited"], portal["exact"], portal["overlap"]) == (2, 1, 2)
    by_domain = {d["domain"]: d for d in s["byDomain"]}
    assert by_domain["Software"]["precision"] == 1.0 and by_domain["IT Services"]["precision"] == 0.0
    assert len(imported.get("/api/admin/label-audit/next", params={"source": "any"}).json()) == 2  # audited ones are skipped
    assert company_client.get("/api/admin/label-audit/summary").status_code == 403
