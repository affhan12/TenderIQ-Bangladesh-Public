from .conftest import tender_id


def test_list_returns_camelcase_paginated_tenders(imported):
    r = imported.get("/api/tenders", params={"pageSize": 2, "sort": "closing_asc"})
    body = r.json()
    assert r.status_code == 200 and body["total"] == 4 and body["page"] == 1 and body["pageSize"] == 2 and len(body["items"]) == 2
    t = body["items"][0]
    assert {"id", "egpTenderId", "title", "organization", "procurementMethod", "publishedAt", "closingAt", "status", "requirementSetStatus", "domains"} <= set(t)
    assert isinstance(t["id"], str) and t["closingAt"].endswith("Z")
    assert "storageKey" not in str(body)


def test_filters_search_status_domain_method_and_dates(imported):
    def egp_ids(**params):
        return sorted(t["egpTenderId"] for t in imported.get("/api/tenders", params={"pageSize": 50, **params}).json()["items"])

    assert egp_ids(q="erp") == ["1400001"]
    assert egp_ids(q="Police") == ["1400002"]
    assert egp_ids(status="closed") == ["1400004"]
    assert egp_ids(status="open") == ["1400001", "1400002", "1400003"]
    assert egp_ids(domain="IT Services") == ["1400001", "1400002"]  # 1400001 has both portal domains
    assert egp_ids(domain="Software") == ["1400001"]
    assert egp_ids(procurementMethod="NCT, LTM") == ["1400002"]
    assert egp_ids(closingFrom="2027-12-16", closingTo="2027-12-31") == ["1400001"]
    assert egp_ids(publishedFrom="2026-11-04") == ["1400002"]
    assert egp_ids(domain="", q="") == ["1400001", "1400002", "1400003", "1400004"]  # blank params ignored
    assert imported.get("/api/tenders", params={"domain": "Nonsense"}).status_code == 422
    assert imported.get("/api/tenders", params={"closingFrom": "15/12/2027"}).status_code == 422


def test_search_escapes_like_wildcards(imported):
    assert imported.get("/api/tenders", params={"q": "%"}).json()["total"] == 0


def test_sorting_and_facets(imported):
    items = imported.get("/api/tenders", params={"sort": "published_desc"}).json()["items"]
    assert items[0]["egpTenderId"] == "1400002"
    facets = imported.get("/api/tenders/facets").json()
    assert "NCT, OTM" in facets["procurementMethods"] and "LGED" in facets["organizations"]
    assert "IT Services" in facets["domains"]


def test_detail_includes_provenance(imported):
    tid = tender_id(imported, "1400001")
    d = imported.get(f"/api/tenders/{tid}").json()
    assert d["egpTenderId"] == "1400001" and len(d["sourceRecords"]) == 2
    assert {x["source"] for x in d["domains"]} == {"portal"}
    assert imported.get("/api/tenders/999999999").status_code == 404


def test_admin_domain_correction_overrides_portal_labels(imported):
    tid = tender_id(imported, "1400003")
    r = imported.patch(f"/api/admin/tenders/{tid}", json={"domain": "Software"})
    assert r.status_code == 200
    assert [d["domain"] for d in r.json()["domains"] if d["source"] == "admin"] == ["Software"]
    ids = [t["egpTenderId"] for t in imported.get("/api/tenders", params={"domain": "Software"}).json()["items"]]
    assert "1400003" in ids
    ids = [t["egpTenderId"] for t in imported.get("/api/tenders", params={"domain": "Construction & Civil Works"}).json()["items"]]
    assert "1400003" not in ids
    assert imported.patch(f"/api/admin/tenders/{tid}", json={"domain": "Space"}).status_code == 422


def test_closing_soon_puts_open_tenders_first_nearest_deadline_on_top(imported):
    items = imported.get("/api/tenders", params={"sort": "closing_soon", "pageSize": 50}).json()["items"]
    statuses = [t["status"] for t in items]
    assert statuses == sorted(statuses, key=lambda s: s != "open")  # every open tender before every closed one
    open_closing = [t["closingAt"] for t in items if t["status"] == "open"]
    assert open_closing == sorted(open_closing)
    assert items[-1]["egpTenderId"] == "1400004"  # the closed one is last
