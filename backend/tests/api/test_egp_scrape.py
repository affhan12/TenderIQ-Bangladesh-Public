"""Daily e-GP scraper against the temporary test database (no network: pages come from a fake source)."""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import func, select

from app.core.config import get_settings
from app.domain.constants import DomainSource, ScrapeRunStatus
from app.domain.csv_import import parse_tender_csv
from app.models import ScrapeRun, Tender, TenderDomain, TenderSourceRecord
from app.scraping.egp_client import EgpFetchError
from app.services import import_service
from app.services.scrape_service import run_scrape
from app.services.tender_service import domain_filter, effective_domains

NOW = datetime(2026, 11, 23, 0, 0)  # naive UTC = 23-Nov-2026 06:00 in Dhaka


def row(tid: str, title: str, published: str, status: str = "Live", nature: str = "Goods", closing: str = "03-Dec-2026 13:00") -> str:
    return (
        f'<tr><td>1</td><td>{tid},<br/>REF/{tid},<br/><label>{status}</label></td>'
        f'<td>{nature},<br /><form><input type="hidden" name="id" value="{tid}" /><a><span><p>{title}</p></span></a></form></td>'
        f"<td>Ministry of Testing,<br/> Test Division</td><td>NCT,<br /> OTM</td><td>{published},<br />{closing}</td></tr>"
    )


class FakeSource:
    base_url = "https://eprocure.gov.bd"
    search_url = "https://eprocure.gov.bd/resources/common/StdTenderSearch.jsp?h=t"

    def __init__(self, pages: list[str] | Exception):
        self.pages = pages
        self.calls: list[int] = []

    def fetch_page(self, page: int, size: int = 50, keyword: str = "") -> str:
        self.calls.append(page)
        if isinstance(self.pages, Exception):
            raise self.pages
        return self.pages[page - 1] if page <= len(self.pages) else ""


PAGE_NEW = (
    row("1376331", "Supply of Desktop Computer and Laptop", "22-Nov-2026 23:46")
    + row("1376330", "Software development for e-filing", "22-Nov-2026 23:45")
    + row("1376327", "Hiring of event management", "22-Nov-2026 20:00", nature="Works")
)
PAGE_OLD = row("1300000", "Road construction at Rangpur", "20-Nov-2026 10:00") + row("1300001", "Old medicines", "20-Nov-2026 09:00")


def _scrape(db, pages, **kw):
    return run_scrape(db, FakeSource(pages) if not isinstance(pages, FakeSource) else pages, settings=get_settings(), now=kw.pop("now", NOW), classify=False, **kw)


def test_first_run_collects_only_the_last_24_hours_and_labels_by_rules(db):
    source = FakeSource([PAGE_NEW, PAGE_OLD, PAGE_OLD])
    summary = run_scrape(db, source, settings=get_settings(), now=NOW, classify=False)
    assert source.calls == [1, 2]  # stopped when a whole page was older than the cutoff
    assert summary.stop_reason == "reached_cutoff"
    assert summary.cutoff_at == datetime(2026, 11, 22, 0, 0)
    # rows of the stop page are still stored (they are inside the overlap of the page)
    assert summary.new_tenders == 5 and summary.unclassified == 1 and summary.rule_labelled == 4  # only "event management" matches no keyword ("fish feed" is Agriculture & Livestock since 2026-12-06)

    hw = db.scalar(select(Tender).where(Tender.egp_tender_id == "1376331"))
    assert hw.portal_status == "Live" and hw.tender_type == "Goods" and hw.portal_category == "Goods"
    assert hw.published_at == datetime(2026, 11, 22, 17, 46)
    assert effective_domains(hw) == ["Hardware"]
    assert {d.source for d in hw.domains} == {DomainSource.RULE.value}
    event = db.scalar(select(Tender).where(Tender.egp_tender_id == "1376327"))
    assert effective_domains(event) == []  # unclassified: stored, but in no domain

    software_ids = set(db.scalars(select(Tender.egp_tender_id).where(domain_filter("Software"))))
    assert software_ids == {"1376330"}

    run = db.scalar(select(ScrapeRun))
    assert run.status == ScrapeRunStatus.SUCCEEDED.value and run.new_tenders == 5 and run.pages_fetched == 2
    assert run.newest_published_at == datetime(2026, 11, 22, 17, 46)
    snapshot = get_settings().storage_dir / "scrapes" / run.snapshot_file
    text = snapshot.read_text(encoding="utf-8-sig")
    assert "1376331" in text and "Hardware" in text
    assert db.scalar(select(func.count(TenderSourceRecord.id))) == 5


def test_second_run_updates_status_without_duplicates(db):
    _scrape(db, [PAGE_NEW, PAGE_OLD])
    later = datetime(2026, 11, 24, 0, 0)
    changed = PAGE_NEW.replace("<label>Live</label>", "<label>Re-Tendered</label>", 1)
    newer = row("1377000", "IT support services", "23-Nov-2026 22:00")
    summary = _scrape(db, [newer + changed, PAGE_OLD], now=later)
    assert summary.cutoff_at == datetime(2026, 11, 22, 5, 46)  # newest of last run minus 12 h overlap
    assert summary.new_tenders == 1
    assert summary.updated_tenders == 1  # status changed
    assert db.scalar(select(func.count(Tender.id))) == 6
    assert db.scalar(select(Tender.portal_status).where(Tender.egp_tender_id == "1376331")) == "Re-Tendered"
    # one extra provenance row for the changed listing, none for unchanged ones
    assert db.scalar(select(func.count(TenderSourceRecord.id))) == 6 + 1
    assert db.scalar(select(func.count(ScrapeRun.id))) == 2


def test_existing_csv_tenders_are_never_overwritten(db):
    csv_content = (
        "serial_no,tender_id,tender_title,organization,category,procurement_method,publication_date,closing_date,source_url\n"
        '1,1376330,"Original title from CSV","Org","Software - Goods","NCT, OTM","22-Nov-2026 23:45,","03-Dec-2026 13:00",u\n'
    ).encode()
    import_service.run_import(db, parse_tender_csv(csv_content, "seed.csv"), None, classify=False)
    _scrape(db, [PAGE_NEW, PAGE_OLD])
    tender = db.scalar(select(Tender).where(Tender.egp_tender_id == "1376330"))
    db.refresh(tender)
    assert tender.canonical_title == "Original title from CSV"
    assert tender.portal_status == "Live"
    sources = set(db.scalars(select(TenderDomain.source).where(TenderDomain.tender_id == tender.id)))
    assert sources == {DomainSource.PORTAL.value}  # no rule labels added to imported tenders


def test_dry_run_changes_nothing(db):
    summary = _scrape(db, [PAGE_NEW, PAGE_OLD], dry_run=True)
    assert summary.dry_run and summary.run_id is None and summary.new_tenders == 5
    assert summary.snapshot_file.endswith("_dryrun.csv")
    assert db.scalar(select(func.count(Tender.id))) == 0
    assert db.scalar(select(func.count(ScrapeRun.id))) == 0


def test_failed_run_is_recorded(db):
    with pytest.raises(EgpFetchError):
        _scrape(db, FakeSource(EgpFetchError("portal down")))
    run = db.scalar(select(ScrapeRun))
    assert run.status == ScrapeRunStatus.FAILED.value and "portal down" in run.error_message
    assert db.scalar(select(func.count(Tender.id))) == 0
    # a failed run does not move the cutoff
    summary = _scrape(db, [PAGE_NEW, PAGE_OLD])
    assert summary.cutoff_at == datetime(2026, 11, 22, 0, 0)


def test_end_of_list_and_page_limit(db):
    assert _scrape(db, [PAGE_NEW]).stop_reason == "end_of_list"
    assert _scrape(db, [PAGE_NEW, PAGE_NEW], now=datetime(2026, 11, 23, 1, 0), max_pages=1).stop_reason == "max_pages"


def test_apply_keyword_rules_only_adds_labels_to_scraped_tenders(db):
    from app.domain.keyword_rules import KeywordRules
    from app.services.scrape_service import apply_keyword_rules

    page = row("1500001", "Procurement of Stationary F.Y 2026-27", "22-Nov-2026 23:46") + row("1500002", "Hiring of event management", "22-Nov-2026 23:40")
    narrow = KeywordRules({"Office Equipment & Furniture": ["Office Stationery"]})
    run_scrape(db, FakeSource([page]), settings=get_settings(), now=NOW, classify=False, rules=narrow)
    csv_content = (
        "serial_no,tender_id,tender_title,organization,category,procurement_method,publication_date,closing_date,source_url\n"
        '1,1500003,"Stationary items","Org","Software - Goods","NCT, OTM","22-Nov-2026 10:00,","03-Dec-2026 13:00",u\n'
    ).encode()
    import_service.run_import(db, parse_tender_csv(csv_content, "seed.csv"), None, classify=False)

    wide = KeywordRules({"Office Equipment & Furniture": ["Office Stationery", "Stationary"]})
    preview = apply_keyword_rules(db, wide, dry_run=True)
    assert (preview.tenders_checked, preview.tenders_newly_labelled, preview.labels_added, preview.still_unclassified) == (2, 1, 1, 1)
    assert db.scalar(select(func.count(TenderDomain.id)).where(TenderDomain.source == DomainSource.RULE.value)) == 0

    result = apply_keyword_rules(db, wide)
    assert result.labels_added == 1
    stationary = db.scalar(select(Tender).where(Tender.egp_tender_id == "1500001"))
    assert effective_domains(stationary) == ["Office Equipment & Furniture"]
    imported = db.scalar(select(Tender).where(Tender.egp_tender_id == "1500003"))
    assert {d.source for d in imported.domains} == {DomainSource.PORTAL.value}  # CSV tender untouched
    assert apply_keyword_rules(db, wide).labels_added == 0  # idempotent


def test_apply_keyword_rules_prune_removes_only_outdated_rule_labels(db):
    from app.domain.keyword_rules import KeywordRules
    from app.services.scrape_service import apply_keyword_rules

    page = row("1500011", "System development works of 11 kV feeder lines", "22-Nov-2026 23:46")
    old = KeywordRules({"Software": ["System Development"], "Electrical & Power Equipment": ["kV"]})
    run_scrape(db, FakeSource([page]), settings=get_settings(), now=NOW, classify=False, rules=old)
    tender = db.scalar(select(Tender).where(Tender.egp_tender_id == "1500011"))
    assert sorted(effective_domains(tender)) == ["Electrical & Power Equipment", "Software"]

    new = KeywordRules({"Software": ["System Development"], "Electrical & Power Equipment": ["kV"]}, {"Software": {"System Development": ["feeder"]}})
    assert apply_keyword_rules(db, new).labels_removed == 0  # without prune nothing is removed
    preview = apply_keyword_rules(db, new, dry_run=True, prune=True)
    assert preview.labels_removed == 1
    db.expire_all()
    assert "Software" in effective_domains(db.get(Tender, tender.id))
    result = apply_keyword_rules(db, new, prune=True)
    assert (result.labels_removed, result.labels_added) == (1, 0)
    db.expire_all()
    assert effective_domains(db.get(Tender, tender.id)) == ["Electrical & Power Equipment"]
