from app.models import ImportBatch, Tender, TenderSourceRecord
from tests.helpers import make_csv

from .conftest import SAMPLE_CSV


def test_preview_reports_problems_without_writing(admin_client, db):
    r = admin_client.post("/api/admin/imports/preview", files={"file": ("tenders.csv", SAMPLE_CSV, "text/csv")})
    p = r.json()
    assert r.status_code == 200
    assert p["totalRows"] == 6 and p["validRows"] == 5 and p["uniqueTenderIds"] == 4
    assert p["duplicateIdsInFile"] == 1 and p["newTenders"] == 4 and p["canImport"] is True
    # Row numbers are file line numbers (header = line 1), as in the frontend preview, so data row 6 is line 7.
    assert p["invalidRows"] == [{"row": 7, "reason": "tender_id must be a 3–9 digit number"}]
    assert db.query(Tender).count() == 0 and db.query(ImportBatch).count() == 0


def test_import_keeps_provenance_and_never_overwrites(admin_client, db):
    r = admin_client.post("/api/admin/imports", files={"file": ("tenders.csv", SAMPLE_CSV, "text/csv")})
    res = r.json()
    assert r.status_code == 201 and res["inserted"] == 4 and res["invalidRows"] == 1
    assert res["modelStatus"].startswith("unavailable")  # no model in API tests; nothing invented
    assert db.query(TenderSourceRecord).count() == 5

    # Same file again is refused unless explicitly allowed.
    again = admin_client.post("/api/admin/imports", files={"file": ("tenders.csv", SAMPLE_CSV, "text/csv")})
    assert again.status_code == 409 and again.json()["code"] == "file_already_imported"

    changed = make_csv('1,1400001,"A DIFFERENT TITLE","Other org","Software - Goods","NCT, OTM","01-Nov-2026 10:00,","20-Dec-2027 13:00",https://x')
    r = admin_client.post("/api/admin/imports", files={"file": ("update.csv", changed, "text/csv")})
    assert r.json()["inserted"] == 0 and r.json()["updated"] == 1
    db.expire_all()
    t = db.query(Tender).filter_by(egp_tender_id="1400001").one()
    assert t.canonical_title == "Supply and installation of ERP software"  # canonical value kept
    assert db.query(TenderSourceRecord).filter_by(tender_id=t.id).count() == 3


def test_import_rejects_wrong_file(admin_client):
    r = admin_client.post("/api/admin/imports", files={"file": ("x.txt", b"hello", "text/plain")})
    assert r.status_code == 422
    r = admin_client.post("/api/admin/imports", files={"file": ("x.csv", b"a,b\n1,2\n", "text/csv")})
    assert r.status_code == 422


def test_company_user_cannot_import(company_client):
    r = company_client.post("/api/admin/imports", files={"file": ("tenders.csv", SAMPLE_CSV, "text/csv")})
    assert r.status_code == 403


def test_existing_ids_maps_known_ids_and_ignores_unknown(admin_client, db, monkeypatch):
    from app.services import import_service

    admin_client.post("/api/admin/imports", files={"file": ("tenders.csv", SAMPLE_CSV, "text/csv")})
    expected = {t.egp_tender_id: t.id for t in db.query(Tender).all()}
    assert len(expected) == 4

    assert import_service._existing_ids(db, []) == {}
    assert import_service._existing_ids(db, ["9999991", "9999992"]) == {}
    found = import_service._existing_ids(db, ["1400001", "9999991", "1400003"])
    assert found == {"1400001": expected["1400001"], "1400003": expected["1400003"]}
    assert all(isinstance(v, int) for v in found.values())

    # Chunking: results are identical when every ID is queried in its own chunk.
    ids = [*expected, "9999993"]
    monkeypatch.setattr(import_service, "CHUNK", 1)
    assert import_service._existing_ids(db, ids) == expected
    monkeypatch.setattr(import_service, "CHUNK", 2)
    assert import_service._existing_ids(db, ids) == expected


def test_preview_counts_existing_tenders_after_import(admin_client):
    admin_client.post("/api/admin/imports", files={"file": ("tenders.csv", SAMPLE_CSV, "text/csv")})
    extra = make_csv('1,1400099,"Network switch supply","BTCL","Hardware - Goods","NCT, OTM","01-Nov-2026 10:00,","20-Dec-2027 13:00",https://x')
    combined = SAMPLE_CSV + extra.split(b"\n", 1)[1]
    p = admin_client.post("/api/admin/imports/preview", files={"file": ("more.csv", combined, "text/csv")}).json()
    assert p["alreadyInDatabase"] == 4 and p["newTenders"] == 1
