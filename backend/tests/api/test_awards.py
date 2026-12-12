"""Contract award insights (e-GP eContracts list): import, tender insights, market summary, chat."""

from sqlalchemy import select

from app.domain.awards import parse_award_csv
from app.models import ContractAward
from app.services import award_service

from .conftest import tender_id

AWARDS_CSV = (
    "tender_id,title,procuring_entity,method,district,signing_date,awarded_to,value_bdt,domain,ministry\n"
    "1400001,Supply and installation of ERP software,Bangladesh Krishi Bank,OTM,Dhaka,2026-11-20,M/S. Smart Technologies (BD) Ltd.,2500000,Software,Finance\n"
    "1390001,Supply and installation of accounting software,Sonali Bank,OTM,Dhaka,2026-10-02,SMART TECHNOLOGIES (BD) LIMITED,1800000,Software,Finance\n"
    "1390002,Development of ERP software for office,DAE,LTM,Pabna,2026-09-15,Web Soft BD,1200000,Software,Agriculture\n"
    "1390003,Construction of school building,LGED,OTM,Bogura,2026-08-01,Rahman Builders,5000000,Construction & Civil Works,LGRD\n"
    "1390004,Supply of desktop computers,DGHS,RFQ,Dhaka,2026-07-10,Star Tech,900000,Hardware,Health\n"
).encode()


def load_awards(db):
    result = award_service.import_awards(db, parse_award_csv(AWARDS_CSV), "awards.csv")
    assert result.inserted == 5 and result.invalid_rows == 0
    return result


def ask(api, message):
    r = api.post("/api/chat", json={"message": message})
    assert r.status_code == 200, r.text
    return r.json()


def test_import_skips_known_awards(db):
    load_awards(db)
    again = award_service.import_awards(db, parse_award_csv(AWARDS_CSV), "awards.csv")
    assert again.inserted == 0 and again.already_present == 5
    dry = award_service.import_awards(db, parse_award_csv(AWARDS_CSV), "awards.csv", dry_run=True)
    assert dry.inserted == 0


def test_tender_insights_show_own_award_and_similar_contracts(imported, company_client, db):
    load_awards(db)
    tid = tender_id(company_client, "1400001")
    r = company_client.get(f"/api/awards/tenders/{tid}")
    assert r.status_code == 200, r.text
    body = r.json()
    assert [a["awardedTo"] for a in body["ownAwards"]] == ["M/S. Smart Technologies (BD) Ltd."]
    similar_ids = [a["egpTenderId"] for a in body["similarAwards"]]
    assert "1400001" not in similar_ids and {"1390001", "1390002"} <= set(similar_ids)
    assert all(0 < a["similarity"] <= 1 for a in body["similarAwards"])
    assert body["typicalValue"]["median"] > 0
    assert body["data"]["totalAwards"] == 5 and "does not predict" in body["note"]

    other = company_client.get(f"/api/awards/tenders/{tender_id(company_client, '1400002')}").json()
    assert other["ownAwards"] == [] and other["similarAwards"] == [] and other["typicalValue"] is None


def test_market_summary_per_domain(imported, company_client, db):
    load_awards(db)
    software = company_client.get("/api/awards/market", params={"domain": "Software"}).json()["domains"]
    assert len(software) == 1
    s = software[0]
    assert s["domain"] == "Software" and s["contracts"] == 3 and s["companies"] == 2
    assert s["topWinners"][0]["contracts"] == 2 and "Smart" in s["topWinners"][0]["name"]
    assert s["top5Share"] == 1.0 and s["methods"][0] == {"method": "OTM", "contracts": 2}

    everything = imported.get("/api/awards/market").json()
    assert [d["domain"] for d in everything["domains"]][0] == "Software"
    assert {d["domain"] for d in everything["domains"]} == {"Software", "Construction & Civil Works", "Hardware"}


def test_company_profile_groups_spellings(imported, company_client, db):
    load_awards(db)
    insights = company_client.get(f"/api/awards/tenders/{tender_id(company_client, '1400001')}").json()
    key = insights["ownAwards"][0]["winnerKey"]
    assert key == "smart technologies (bd) ltd"
    r = company_client.get("/api/awards/companies", params={"key": key})
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["contracts"] == 2 and p["totalValueBdt"] == 4300000
    assert len(p["otherSpellings"]) == 1 and p["domains"] == [{"label": "Software", "contracts": 2}]
    assert [a["egpTenderId"] for a in p["awards"]] == ["1400001", "1390001"]  # most recent first
    assert p["firstSigningDate"] == "2026-10-02" and p["lastSigningDate"] == "2026-11-20"
    assert company_client.get("/api/awards/companies", params={"key": "nobody"}).status_code == 404


def test_overview_list_and_winners(imported, company_client, db):
    load_awards(db)
    o = company_client.get("/api/awards/overview").json()
    assert o["domain"] is None and o["contracts"] == 5 and o["companies"] == 4
    assert [b["label"] for b in o["valueBands"]][0] == "Under 1 lakh"
    assert {b["label"]: b["contracts"] for b in o["valueBands"]}["5–25 lakh"] == 3
    assert o["topWinners"][0]["winnerKey"] == "smart technologies (bd) ltd"
    assert o["domains"][0] == {"label": "Software", "contracts": 3}
    assert o["ministries"][0] == {"label": "Finance", "contracts": 2}

    sw = company_client.get("/api/awards/overview", params={"domain": "Software"}).json()
    assert sw["domain"] == "Software" and sw["contracts"] == 3 and sw["top5Share"] == 1.0

    page = company_client.get("/api/awards/list", params={"q": "software", "pageSize": 2}).json()
    assert page["total"] == 3 and [a["egpTenderId"] for a in page["items"]] == ["1400001", "1390001"]
    assert company_client.get("/api/awards/list", params={"q": "rahman"}).json()["total"] == 1

    found = company_client.get("/api/awards/winners", params={"q": "smart"}).json()
    assert len(found) == 1 and found[0]["contracts"] == 2
    assert len(company_client.get("/api/awards/winners", params={"domain": "Hardware"}).json()) == 1


def test_other_awards_get_keyword_rule_domains(db, company_client):
    csv = (
        "tender_id,title,procuring_entity,method,district,signing_date,awarded_to,value_bdt,domain,ministry\n"
        "1395001,Procurement of Dietary Articles (Rice and Vegetables),Central Jail,OTM,Dhaka,2026-11-01,Rahim Store,300000,Other,Home\n"
        "1395002,Porter Works and General Transport,Port,RFQ,Chattogram,2026-11-02,Karim Traders,50000,Other,Shipping\n"
    ).encode()
    award_service.import_awards(db, parse_award_csv(csv), "other.csv")
    food = company_client.get("/api/awards/overview", params={"domain": "Food & Dietary Supplies"}).json()
    assert food["contracts"] == 1 and food["topWinners"][0]["name"] == "Rahim Store"
    stored = db.scalar(select(ContractAward.domains).where(ContractAward.egp_tender_id == "1395001"))
    assert stored == "Other"  # the stored model label is not changed


def test_award_endpoints_need_sign_in(client):
    assert client.get("/api/awards/market").status_code == 401


def test_chat_answers_who_wins(imported, company_client, db):
    empty = ask(company_client, "Who usually wins software tenders?")
    assert empty["intent"] == "market_winners" and "not been imported" in empty["reply"]

    load_awards(db)
    body = ask(company_client, "Who usually wins software tenders?")
    assert "3 Software contracts went to 2 companies" in body["reply"] and "Smart" in body["reply"]
    assert "not a prediction" in body["reply"]

    own = ask(company_client, "Which company won tender 1400001?")
    assert own["intent"] == "market_winners"
    assert "was awarded to M/S. Smart Technologies (BD) Ltd." in own["reply"] and own["tenders"][0]["egpTenderId"] == "1400001"

    bangla = ask(company_client, "সফটওয়্যার টেন্ডার কে বেশি জেতে?")  # answered in English
    assert bangla["intent"] == "market_winners" and "3 Software contracts" in bangla["reply"]
