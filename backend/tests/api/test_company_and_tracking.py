from tests.helpers import make_text_pdf

from .conftest import register, tender_id


def test_profile_crud_returns_full_company(company_client):
    p = company_client.get("/api/company/profile").json()
    assert p["profileStatus"] == "incomplete" and p["legalName"] == "Acme Software Ltd"
    r = company_client.post("/api/company/projects", json={"title": "Bank ERP rollout", "domainId": "Software", "contractValueBdt": 12000000, "endDate": "2025-06-30"})
    assert r.status_code == 201 and r.json()["projects"][0]["title"] == "Bank ERP rollout"
    pid = r.json()["projects"][0]["id"]
    assert company_client.post("/api/company/financials", json={"fiscalYear": "2024-26", "turnoverBdt": 1, "liquidAssetsBdt": 1}).status_code == 422
    assert company_client.post("/api/company/financials", json={"fiscalYear": "2024-25", "turnoverBdt": 1, "liquidAssetsBdt": 1}).status_code == 201
    assert company_client.post("/api/company/financials", json={"fiscalYear": "2024-25", "turnoverBdt": 1, "liquidAssetsBdt": 1}).status_code == 409
    assert company_client.delete(f"/api/company/projects/{pid}").json()["projects"] == []


def test_file_upload_validation_and_privacy(company_client, make_client, tmp_path):
    pdf = make_text_pdf(tmp_path / "t.pdf", ["Trade licence"])
    r = company_client.post("/api/company/files", files={"file": ("licence.pdf", pdf, "application/pdf")}, data={"file_purpose": "trade_licence"})
    assert r.status_code == 201
    f = r.json()
    assert "storageKey" not in f and "path" not in str(f).lower()
    fake = company_client.post("/api/company/files", files={"file": ("x.pdf", b"<html>", "application/pdf")}, data={"file_purpose": "trade_licence"})
    assert fake.status_code == 422
    exe = company_client.post("/api/company/files", files={"file": ("x.exe", b"MZ", "application/octet-stream")}, data={"file_purpose": "other"})
    assert exe.status_code == 422
    dl = company_client.get(f"/api/company/files/{f['id']}/download")
    assert dl.status_code == 200 and dl.content.startswith(b"%PDF")
    other = make_client()
    register(other, email="other@example.com", name="Other Co Ltd")
    assert other.get(f"/api/company/files/{f['id']}/download").status_code == 404
    assert other.delete(f"/api/company/files/{f['id']}").status_code == 404
    assert company_client.delete(f"/api/company/files/{f['id']}").status_code == 204


def test_tracking_lifecycle_and_isolation(imported, company_client, make_client):
    tid = tender_id(imported, "1400002")
    r = company_client.post("/api/tracked-tenders", json={"tenderId": tid})
    assert r.status_code == 201 and r.json()["status"] == "saved"
    again = company_client.post("/api/tracked-tenders", json={"tenderId": tid})
    assert again.json()["id"] == r.json()["id"]  # idempotent, no duplicate
    item = r.json()["id"]
    for status in ("preparing", "submitted", "won"):
        assert company_client.patch(f"/api/tracked-tenders/{item}", json={"status": status}).json()["status"] == status
    assert company_client.patch(f"/api/tracked-tenders/{item}", json={"status": "applied"}).status_code == 422
    other = make_client()
    register(other, email="other@example.com", name="Other Co Ltd")
    assert other.get("/api/tracked-tenders").json() == []
    assert other.patch(f"/api/tracked-tenders/{item}", json={"status": "lost"}).status_code == 404
    dash = company_client.get("/api/dashboard/company").json()
    assert dash["trackedApplications"] == 1 and dash["savedTenders"] == 0
    assert [x["name"] for x in dash["trackingByStatus"]] == ["saved", "preparing", "submitted", "won", "lost"]
    assert sum(x["count"] for x in dash["trackingByStatus"]) == 1
    assert company_client.delete(f"/api/tracked-tenders/{item}").status_code == 204
    assert company_client.get("/api/tracked-tenders").json() == []


def test_admin_dashboard_statistics_and_activities(imported):
    d = imported.get("/api/admin/dashboard").json()
    assert d["totalTenders"] == 4 and d["openTenders"] == 3 and d["closedTenders"] == 1
    assert len(d["publishedByDay"]) == 30 and d["byRequirementStatus"]["no_document"] == 4
    assert {x["name"] for x in d["companyVerification"]} == {"Verified", "Awaiting review", "Rejected", "Documents missing"}
    s = imported.get("/api/admin/statistics").json()
    assert s["byRequirementStatus"]["no_document"] == 4 and s["matchingScope"]["inScopeOpen"] == 3
    t = s["totals"]
    assert t["total"] == 4 and t["open"] == 3 and t["closed"] == 1 and t["imported"] == 4 and t["scraped"] == 0
    assert t["unclassified"] == 0 and {x["name"]: x["count"] for x in s["labelSources"]}["e-GP collection label"] == 4
    assert len(s["publishedByDay"]) == 30 and s["topOrganizations"][0]["count"] == 1
    acts = imported.get("/api/admin/activities").json()
    assert any(a["kind"] == "dataset_imported" for a in acts)
