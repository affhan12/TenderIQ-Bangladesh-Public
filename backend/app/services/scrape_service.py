"""Daily collection of new e-GP tenders into the database.

One run:
1. Works out the cutoff: newest publication time of the last successful run minus an overlap
   (first run: now minus ``egp_first_run_hours``; no older backfill).
2. Reads the public search newest-first, ``egp_page_size`` tenders per page, until a page contains
   only tenders published before the cutoff, the list ends, or ``egp_max_pages`` is reached.
3. Saves every row read as a CSV snapshot in private storage (evidence of what the portal showed).
4. New tenders are inserted with their portal status, a provenance record, keyword-rule domain labels
   (source ``rule``) and model suggestions. Tenders already in the database are never overwritten:
   only their portal status is updated, and a changed listing row is added as provenance.
5. Records the run in ``scrape_runs`` (also when it fails).
"""

from __future__ import annotations

import csv
import hashlib
import io
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.domain.constants import DomainSource, RequirementSetStatus, ScrapeRunStatus
from app.domain.dates import utcnow
from app.domain.keyword_rules import KeywordRules, default_rules
from app.models import ImportBatch, ScrapeRun, Tender, TenderDomain, TenderSourceRecord
from app.scraping.egp_listing import ListingRow, SkippedRow, parse_listing

from .activity import log_admin
from .classification_service import add_model_labels, get_classifier
from .import_service import _existing_ids

logger = logging.getLogger(__name__)

SNAPSHOT_COLUMNS = (
    "page",
    "egp_tender_id",
    "reference_no",
    "portal_status",
    "tender_nature",
    "tender_title",
    "organization",
    "procurement_method",
    "publication_date",
    "closing_date",
    "rule_domains",
    "skipped_reason",
)


class ListingSource(Protocol):
    base_url: str

    @property
    def search_url(self) -> str: ...

    def fetch_page(self, page: int, size: int = 50, keyword: str = "") -> str: ...


@dataclass(slots=True)
class _Fetched:
    rows: list[tuple[int, ListingRow]] = field(default_factory=list)
    skipped: list[tuple[int, SkippedRow]] = field(default_factory=list)
    pages: int = 0
    newest: datetime | None = None
    stop_reason: str = ""


@dataclass(slots=True)
class ScrapeSummary:
    run_id: int | None
    dry_run: bool
    cutoff_at: datetime
    pages_fetched: int
    rows_seen: int
    invalid_rows: int
    new_tenders: int
    updated_tenders: int
    unchanged_tenders: int
    rule_labelled: int
    unclassified: int
    model_labels: int
    model_status: str
    newest_published_at: datetime | None
    stop_reason: str
    snapshot_file: str | None


def determine_cutoff(db: Session, now: datetime, settings: Settings) -> datetime:
    last = db.scalar(
        select(ScrapeRun)
        .where(ScrapeRun.status == ScrapeRunStatus.SUCCEEDED.value, ScrapeRun.newest_published_at.is_not(None))
        .order_by(ScrapeRun.started_at.desc(), ScrapeRun.id.desc())
        .limit(1)
    )
    if last is None or last.newest_published_at is None:
        return now - timedelta(hours=settings.egp_first_run_hours)
    return last.newest_published_at - timedelta(hours=settings.egp_overlap_hours)


def fetch_new_rows(source: ListingSource, cutoff: datetime, page_size: int, max_pages: int) -> _Fetched:
    """Read pages newest-first until every row of a page is older than ``cutoff``."""
    result = _Fetched()
    seen: set[str] = set()
    for page in range(1, max_pages + 1):
        parsed = parse_listing(source.fetch_page(page, page_size))
        result.pages = page
        if parsed.is_empty:
            result.stop_reason = "end_of_list"
            return result
        for s in parsed.skipped:
            result.skipped.append((page, s))
        for row in parsed.rows:
            if result.newest is None or row.published_at > result.newest:
                result.newest = row.published_at
            if row.egp_tender_id in seen:  # the list can shift while it is being read
                continue
            seen.add(row.egp_tender_id)
            result.rows.append((page, row))
        if parsed.rows and all(r.published_at < cutoff for r in parsed.rows):
            result.stop_reason = "reached_cutoff"
            return result
    result.stop_reason = "max_pages"
    logger.warning("e-GP scrape stopped at the page limit; some new tenders may be missing", extra={"max_pages": max_pages})
    return result


def _snapshot(fetched: _Fetched, rules: KeywordRules) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(SNAPSHOT_COLUMNS)
    for page, row in fetched.rows:
        domains = "; ".join(m.domain for m in rules.match(row.title))
        raw = row.raw()
        writer.writerow([page, *(raw[c] for c in SNAPSHOT_COLUMNS[1:10]), domains, ""])
    for page, s in fetched.skipped:
        writer.writerow([page, "", "", "", "", s.text, "", "", "", "", "", s.reason])
    return buffer.getvalue().encode("utf-8-sig")


def _write_snapshot(content: bytes, settings: Settings, started: datetime, dry_run: bool) -> Path:
    folder = settings.storage_dir / "scrapes"
    folder.mkdir(parents=True, exist_ok=True)
    name = f"egp_{started:%Y%m%d_%H%M%S}{'_dryrun' if dry_run else ''}.csv"
    path = folder / name
    path.write_bytes(content)
    return path


def _new_tender(row: ListingRow, source_url: str, seen_at: datetime) -> Tender:
    return Tender(
        egp_tender_id=row.egp_tender_id,
        canonical_title=row.title,
        organization=row.organization[:512],
        procurement_method=row.procurement_method[:64],
        tender_type=row.tender_nature[:64],
        portal_category=(row.tender_nature or "Not shown")[:128],
        published_at=row.published_at,
        closing_at=row.closing_at,
        source_url=source_url,
        requirement_set_status=RequirementSetStatus.NO_DOCUMENT.value,
        portal_status=row.portal_status[:32] or None,
        portal_status_seen_at=seen_at,
    )


def run_scrape(
    db: Session,
    source: ListingSource,
    *,
    settings: Settings | None = None,
    now: datetime | None = None,
    rules: KeywordRules | None = None,
    dry_run: bool = False,
    classify: bool = True,
    max_pages: int | None = None,
) -> ScrapeSummary:
    settings = settings or get_settings()
    rules = rules or default_rules()
    started = now or utcnow()
    cutoff = determine_cutoff(db, started, settings)
    page_size = settings.egp_page_size
    run: ScrapeRun | None = None
    if not dry_run:
        run = ScrapeRun(status=ScrapeRunStatus.RUNNING.value, started_at=started, base_url=source.base_url[:255], page_size=page_size, cutoff_at=cutoff)
        db.add(run)
        db.commit()
    try:
        fetched = fetch_new_rows(source, cutoff, page_size, max_pages or settings.egp_max_pages)
        content = _snapshot(fetched, rules)
        snapshot = _write_snapshot(content, settings, started, dry_run)
        counts = {"new": 0, "updated": 0, "unchanged": 0, "rule": 0, "unclassified": 0}
        model_added, model_status = 0, "not_requested"
        if dry_run:
            existing = _existing_ids(db, [r.egp_tender_id for _, r in fetched.rows]) if fetched.rows else {}
            for _, row in fetched.rows:
                if row.egp_tender_id in existing:
                    counts["unchanged"] += 1
                    continue
                counts["new"] += 1
                counts["rule" if rules.match(row.title) else "unclassified"] += 1
        else:
            assert run is not None
            batch = ImportBatch(
                file_name=snapshot.name[:255],
                sha256=hashlib.sha256(content).hexdigest(),
                total_rows=len(fetched.rows) + len(fetched.skipped),
                valid_rows=len(fetched.rows),
                invalid_rows=len(fetched.skipped),
                title_conflicts=0,
                imported_by=None,
            )
            db.add(batch)
            db.flush()
            new_tenders = _store(db, fetched, batch, rules, source.search_url, started, counts)
            if classify and new_tenders:
                classifier, status = get_classifier()
                if classifier is None:
                    model_status = f"unavailable: {status.error}"
                else:
                    model_added = add_model_labels(db, new_tenders, classifier)
                    model_status = "ok"
            batch.inserted, batch.updated, batch.skipped = counts["new"], counts["updated"], counts["unchanged"]
            run.status = ScrapeRunStatus.SUCCEEDED.value
            run.finished_at = utcnow()
            run.pages_fetched = fetched.pages
            run.rows_seen = len(fetched.rows)
            run.invalid_rows = len(fetched.skipped)
            run.new_tenders, run.updated_tenders, run.unchanged_tenders = counts["new"], counts["updated"], counts["unchanged"]
            run.rule_labelled, run.unclassified, run.model_labels = counts["rule"], counts["unclassified"], model_added
            run.newest_published_at = fetched.newest
            run.stop_reason = fetched.stop_reason
            run.snapshot_file = snapshot.name[:255]
            run.import_batch_id = batch.id
            log_admin(
                db,
                None,
                "egp_scrape",
                f"e-GP scrape: {counts['new']} new tenders ({counts['unclassified']} unclassified), {counts['updated']} status updates, "
                f"{len(fetched.skipped)} unreadable rows, {fetched.pages} pages, stopped: {fetched.stop_reason}",
            )
            db.commit()
        logger.info("e-GP scrape finished", extra={"dry_run": dry_run, "pages": fetched.pages, **counts})
        return ScrapeSummary(
            run_id=run.id if run else None,
            dry_run=dry_run,
            cutoff_at=cutoff,
            pages_fetched=fetched.pages,
            rows_seen=len(fetched.rows),
            invalid_rows=len(fetched.skipped),
            new_tenders=counts["new"],
            updated_tenders=counts["updated"],
            unchanged_tenders=counts["unchanged"],
            rule_labelled=counts["rule"],
            unclassified=counts["unclassified"],
            model_labels=model_added,
            model_status=model_status,
            newest_published_at=fetched.newest,
            stop_reason=fetched.stop_reason,
            snapshot_file=snapshot.name,
        )
    except Exception as exc:
        db.rollback()
        if run is not None:
            failed = db.get(ScrapeRun, run.id)
            if failed is not None:
                failed.status = ScrapeRunStatus.FAILED.value
                failed.finished_at = utcnow()
                failed.error_message = f"{type(exc).__name__}: {exc}"[:1000]
                db.commit()
        logger.exception("e-GP scrape failed")
        raise


def _store(db: Session, fetched: _Fetched, batch: ImportBatch, rules: KeywordRules, source_url: str, seen_at: datetime, counts: dict[str, int]) -> list[Tender]:
    ids = [r.egp_tender_id for _, r in fetched.rows]
    existing = _existing_ids(db, ids) if ids else {}
    known_hashes: dict[int, set[str]] = {}
    if existing:
        for tid, h in db.execute(select(TenderSourceRecord.tender_id, TenderSourceRecord.row_hash).where(TenderSourceRecord.tender_id.in_(list(existing.values())))):
            known_hashes.setdefault(tid, set()).add(h)
    new_tenders: list[Tender] = []
    for position, (_page, row) in enumerate(fetched.rows, start=1):
        tender_pk = existing.get(row.egp_tender_id)
        if tender_pk is None:
            tender = _new_tender(row, source_url, seen_at)
            db.add(tender)
            db.flush()
            new_tenders.append(tender)
            counts["new"] += 1
            matches = rules.match(row.title)
            for m in matches:
                db.add(TenderDomain(tender_id=tender.id, domain=m.domain, source=DomainSource.RULE.value))
            counts["rule" if matches else "unclassified"] += 1
            db.add(_record(tender.id, batch.id, position, row))
            continue
        tender = db.get(Tender, tender_pk)
        assert tender is not None
        changed = False
        status = row.portal_status[:32] or None
        if status and status != tender.portal_status:
            tender.portal_status = status
            changed = True
        tender.portal_status_seen_at = seen_at
        if row.row_hash not in known_hashes.setdefault(tender_pk, set()):
            known_hashes[tender_pk].add(row.row_hash)
            db.add(_record(tender_pk, batch.id, position, row))
            changed = True
        counts["updated" if changed else "unchanged"] += 1
    db.flush()
    return new_tenders


def _record(tender_id: int, batch_id: int, position: int, row: ListingRow) -> TenderSourceRecord:
    return TenderSourceRecord(
        tender_id=tender_id,
        import_batch_id=batch_id,
        row_number=position,
        title=row.title,
        portal_category=(row.tender_nature or "Not shown")[:128],
        row_hash=row.row_hash,
        raw_row=row.raw_json,
    )


@dataclass(slots=True)
class RuleRelabelSummary:
    dry_run: bool
    tenders_checked: int
    tenders_newly_labelled: int
    labels_added: int
    still_unclassified: int
    labels_removed: int = 0


def apply_keyword_rules(db: Session, rules: KeywordRules | None = None, *, dry_run: bool = False, prune: bool = False) -> RuleRelabelSummary:
    """Add missing keyword-rule labels to tenders that have no collection or admin label (the scraped ones).

    Used after the keyword list grows. By default only adds labels. With ``prune`` it also removes
    keyword-rule labels the current rules no longer give (after an exclusion is added); collection,
    admin and model labels are never touched. CSV-imported tenders are not touched at all.
    """
    rules = rules or default_rules()
    has_label = select(TenderDomain.tender_id).where(TenderDomain.source.in_([DomainSource.PORTAL.value, DomainSource.ADMIN.value]))
    tenders = list(db.scalars(select(Tender).where(Tender.id.not_in(has_label)).order_by(Tender.id)))
    checked, newly, added, unclassified, removed = len(tenders), 0, 0, 0, 0
    for tender in tenders:
        current = {d.domain for d in tender.domains if d.source == DomainSource.RULE.value}
        wanted = [m.domain for m in rules.match(tender.canonical_title)]
        missing = [d for d in wanted if d not in current]
        stale = [d for d in tender.domains if d.source == DomainSource.RULE.value and d.domain not in wanted] if prune else []
        kept = current - {d.domain for d in stale}
        if not current and missing:
            newly += 1
        if not kept and not missing:
            unclassified += 1
        if not dry_run:
            for domain in missing:
                db.add(TenderDomain(tender_id=tender.id, domain=domain, source=DomainSource.RULE.value))
            for label in stale:
                db.delete(label)
        added += len(missing)
        removed += len(stale)
    if dry_run:
        db.rollback()
    else:
        log_admin(
            db, None, "keyword_rules_applied",
            f"Keyword rules re-applied: {added} labels added to {newly} previously unclassified tenders, {removed} outdated rule labels removed; {unclassified} still unclassified",
        )
        db.commit()
    return RuleRelabelSummary(dry_run, checked, newly, added, unclassified, removed)
