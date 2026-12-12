"""Chatbot API against the temporary test database (no network, no LLM)."""

from sqlalchemy import func, select

from app.models import ChatMessage
from tests.helpers import make_csv


def ask(api, message):
    r = api.post("/api/chat", json={"message": message})
    assert r.status_code == 200, r.text
    return r.json()


def test_search_and_deadline_answers_come_from_the_database(imported, company_client):
    body = ask(company_client, "Software er open tender dekhao")
    assert body["intent"] == "search_tenders" and body["understood"]
    assert [t["egpTenderId"] for t in body["tenders"]] == ["1400001"]
    assert body["reply"].startswith("1 open Software tenders")

    body = ask(company_client, "1400001 er deadline kobe?")
    assert body["intent"] == "tender_deadline" and body["confidence"] == 1.0  # decided by a cue rule
    assert "20 Dec 2027, 13:00" in body["reply"] and "day(s) left" in body["reply"]

    bangla = ask(company_client, "১৪০০০০১ এর ডেডলাইন কবে?")  # understood in Bangla, answered in English
    assert bangla["reply"].startswith("Tender 1400001 closes on") and "20 Dec 2027, 13:00" in bangla["reply"]

    closed = ask(company_client, "1400004 er deadline kobe?")
    assert "closed on" in closed["reply"]

    missing = ask(company_client, "9999999 er deadline kobe?")
    assert "Tender 9999999 was not found" in missing["reply"]

    follow_up = ask(company_client, "oita kobe close hobe?")  # no ID: the tender of the previous answer (1400004)
    assert follow_up["intent"] == "tender_deadline" and "1400004" in follow_up["reply"]


def test_details_requirements_and_eligibility_scope(imported, company_client):
    details = ask(company_client, "1400002 er details dao")
    assert details["intent"] == "tender_details" and "Bangladesh Police" in details["reply"] and "IT Services" in details["reply"]

    docs = ask(company_client, "1400002 e ki ki document lagbe?")
    assert docs["intent"] == "required_documents" and "No tender document has been uploaded" in docs["reply"]
    assert docs["link"]["url"].startswith("https://")

    elig = ask(company_client, "1400003 e ami eligible?")
    assert elig["intent"] == "my_eligibility" and "not finished reviewing" in elig["reply"]

    tracked = ask(company_client, "Amar saved tender gulo dekhao")
    assert tracked["intent"] == "my_tracked" and "not saved any tenders" in tracked["reply"]


def test_roles_are_enforced(imported, company_client):
    assert "administrators only" in ask(company_client, "Koto gula review baki?")["reply"]
    assert "company accounts" in ask(imported, "Amar saved tender gulo dekhao")["reply"]
    status = ask(imported, "Scraper status")
    assert status["intent"] == "admin_scraper_status" and "has not run yet" in status["reply"]
    reviews = ask(imported, "Koto gula review baki?")
    assert reviews["reply"].startswith("0 tenders wait for requirement review")


def test_off_topic_gets_suggestions_and_everything_is_stored(imported, company_client, db):
    body = ask(company_client, "tell me a joke")
    assert not body["understood"] and body["intent"] == "unknown" and body["suggestions"]
    ask(company_client, "hello")
    ask(imported, "hello")
    history = company_client.get("/api/chat/history").json()
    assert [h["message"] for h in history] == ["tell me a joke", "hello"]  # own messages only, oldest first
    assert db.scalar(select(func.count(ChatMessage.id))) == 3
    s = company_client.get("/api/chat/suggestions").json()
    assert "Show open software tenders" in s["suggestions"] and "saved" in s["notice"]
    admin_s = imported.get("/api/chat/suggestions").json()
    assert "What is the status of the daily scraper?" in admin_s["suggestions"]


def test_validation_and_authentication(client, company_client):
    assert client.post("/api/chat", json={"message": "hello"}).status_code == 401
    assert company_client.post("/api/chat", json={"message": ""}).status_code == 422
    assert company_client.post("/api/chat", json={"message": "x" * 501}).status_code == 422


def test_domain_search_lists_only_tenders_whose_title_supports_the_domain(imported, company_client):
    # A tender the e-GP keyword search labelled Software although its title is civil work.
    extra = make_csv(
        '1,1400009,"Construction of drain at Bakalia","LGED","Software - Works","NCT, OTM","01-Nov-2026 10:00,","10-Dec-2027 12:00",https://x',
        # "System Development" alone is too generic to count as software.
        '2,1400010,"GIS switching stations under Grid Power Evacuation System Development Project","WZPDCL","Software - Goods","ICT, OTM","01-Nov-2026 10:00,","11-Dec-2027 12:00",https://x',
    )
    assert imported.post("/api/admin/imports", files={"file": ("extra.csv", extra, "text/csv")}).status_code == 201

    body = ask(company_client, "Show me open software tenders")
    assert [t["egpTenderId"] for t in body["tenders"]] == ["1400001"]
    assert body["reply"].startswith("1 open Software tenders") and "2 more are labelled Software" in body["reply"]


def test_follow_up_questions_and_suggestions_after_every_reply(imported, company_client):
    details = ask(company_client, "1400002 er details dao")
    assert "Am I eligible for tender 1400002?" in details["suggestions"] and len(details["suggestions"]) <= 4
    docs = ask(company_client, "eta te ki ki lagbe?")  # follow-up without an ID
    assert docs["intent"] == "required_documents" and "1400002" in docs["reply"]
    assert all("documents are required" not in q for q in docs["suggestions"])  # not the question just asked
    search = ask(company_client, "Software er open tender dekhao")
    assert "Show the details of tender 1400001" in search["suggestions"]  # one result: questions about that tender


def test_new_questions_verification_checklist_recommendations_account(imported, company_client):
    v = ask(company_client, "Is my company verified?")
    assert v["intent"] == "verification" and "not verified yet" in v["reply"] and v["link"]["url"] == "/app/documents"
    admin_v = ask(imported, "How many companies are waiting for verification?")
    assert admin_v["intent"] == "verification" and admin_v["reply"].startswith("Companies:")
    rec = ask(company_client, "Which tenders should I bid for?")
    assert rec["intent"] == "recommend_tenders" and "domain" in rec["reply"]
    company_client.put(
        "/api/company/profile", json={"legalName": "Acme Software Ltd", "companyType": "Private Limited Company", "district": "Dhaka", "yearEstablished": 2015, "domains": ["Software"]}
    )
    rec = ask(company_client, "Which tenders should I bid for?")
    assert "1400001" in rec["reply"] and [t["egpTenderId"] for t in rec["tenders"]] == ["1400001"]
    chk = ask(company_client, "What is left in my bid checklist for 1400001?")
    assert chk["intent"] == "bid_checklist" and "Bid preparation for 1400001" in chk["reply"] and "Still to do" in chk["reply"]
    acc = ask(company_client, "password bhule gesi")
    assert acc["intent"] == "account_help" and "Forgot password" in acc["reply"]
    help_ = ask(company_client, "eligibility check hocche na keno")
    assert help_["intent"] == "eligibility_help" and "Upload the tender notice PDF" in help_["reply"]

