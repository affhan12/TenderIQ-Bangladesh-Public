"""Controlled CSV import of e-GP tenders with preview, duplicate detection and provenance."""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ValidationAppError
from app.domain.constants import DomainSource, RequirementSetStatus
from app.domain.csv_import import ParsedCsv, TenderGroup
from app.models import ImportBatch, Tender, TenderDomain, TenderSourceRecord, User
from app.schemas.admin import CsvImportResult, CsvInvalidRow, CsvPreviewOut

from .activity import log_admin
from .classification_service import add_model_labels, get_classifier

logger = logging.getLogger(__name__)
CHUNK = 900


def _existing_ids(db: Session, egp_ids: list[str]) -> dict[str, int]:
    found: dict[str, int] = {}
    for i in range(0, len(egp_ids), CHUNK):
        part = egp_ids[i : i + CHUNK]
        # Materialise the rows first: a Result has a .keys() method, so dict(result) would treat it as a mapping.
        rows = db.execute(select(Tender.egp_tender_id, Tender.id).where(Tender.egp_tender_id.in_(part))).tuples().all()
        found.update(dict(rows))
    return found


def preview(db: Session, parsed: ParsedCsv) -> CsvPreviewOut:
    existing = _existing_ids(db, list(parsed.groups)) if parsed.groups else {}
    sample = [g.canonical.raw for g in list(parsed.groups.values())[:5]]
    return CsvPreviewOut(
        file_name=parsed.file_name,
        sha256=parsed.sha256,
        total_rows=parsed.total_rows,
        valid_rows=parsed.valid_rows,
        unique_tender_ids=parsed.unique_tender_ids,
        duplicate_ids_in_file=parsed.duplicate_rows,
        title_conflicts=parsed.title_conflicts,
        already_in_database=len(existing),
        new_tenders=parsed.unique_tender_ids - len(existing),
        invalid_rows=[CsvInvalidRow(row=r.row_number, reason=r.reason) for r in parsed.invalid_rows[:200]],
        missing_columns=parsed.missing_columns,
        sample=sample,
        can_import=parsed.can_import,
        already_imported_file=db.scalar(select(ImportBatch.id).where(ImportBatch.sha256 == parsed.sha256).limit(1)) is not None,
    )


def _new_tender(group: TenderGroup) -> Tender:
    c = group.canonical
    return Tender(
        egp_tender_id=group.egp_tender_id,
        canonical_title=c.title,
        organization=c.organization,
        procurement_method=c.procurement_method,
        tender_type=c.tender_type,
        portal_category=f"{c.portal_domain} - {c.tender_type}" if c.tender_type else c.portal_domain,
        published_at=c.published_at,
        closing_at=c.closing_at,
        source_url=c.source_url or None,
        requirement_set_status=RequirementSetStatus.NO_DOCUMENT.value,
    )


def run_import(db: Session, parsed: ParsedCsv, actor: User | None, classify: bool = True) -> CsvImportResult:
    """Insert new tenders and add provenance to existing ones. Existing canonical values are never overwritten."""
    if not parsed.can_import:
        raise ValidationAppError("The file cannot be imported: " + (f"missing columns {parsed.missing_columns}" if parsed.missing_columns else "no valid rows"))

    batch = ImportBatch(
        file_name=parsed.file_name[:255],
        sha256=parsed.sha256,
        total_rows=parsed.total_rows,
        valid_rows=parsed.valid_rows,
        invalid_rows=len(parsed.invalid_rows),
        title_conflicts=parsed.title_conflicts,
        imported_by=actor.id if actor else None,
    )
    db.add(batch)
    db.flush()

    existing = _existing_ids(db, list(parsed.groups))
    known_hashes: dict[int, set[str]] = {}
    known_portal: dict[int, set[str]] = {}
    ids = list(existing.values())
    for i in range(0, len(ids), CHUNK):
        part = ids[i : i + CHUNK]
        for tid, h in db.execute(select(TenderSourceRecord.tender_id, TenderSourceRecord.row_hash).where(TenderSourceRecord.tender_id.in_(part))):
            known_hashes.setdefault(tid, set()).add(h)
        for tid, d in db.execute(select(TenderDomain.tender_id, TenderDomain.domain).where(TenderDomain.tender_id.in_(part), TenderDomain.source == DomainSource.PORTAL.value)):
            known_portal.setdefault(tid, set()).add(d)

    inserted, updated, skipped = 0, 0, 0
    new_tenders: list[Tender] = []
    for n, group in enumerate(parsed.groups.values(), start=1):
        tender_id = existing.get(group.egp_tender_id)
        is_existing = tender_id is not None
        if tender_id is None:
            tender = _new_tender(group)
            db.add(tender)
            db.flush()
            tender_id = tender.id
            new_tenders.append(tender)
            inserted += 1
            changed = True
        else:
            changed = False
        hashes = known_hashes.setdefault(tender_id, set())
        portal = known_portal.setdefault(tender_id, set())
        for row in group.rows:
            if row.row_hash in hashes:
                continue
            hashes.add(row.row_hash)
            db.add(
                TenderSourceRecord(
                    tender_id=tender_id,
                    import_batch_id=batch.id,
                    row_number=row.row_number,
                    title=row.title,
                    portal_category=f"{row.portal_domain} - {row.tender_type}" if row.tender_type else row.portal_domain,
                    row_hash=row.row_hash,
                    raw_row=row.raw_json,
                )
            )
            changed = True
            if row.portal_domain not in portal:
                portal.add(row.portal_domain)
                db.add(TenderDomain(tender_id=tender_id, domain=row.portal_domain, source=DomainSource.PORTAL.value))
        if is_existing:
            if changed:
                updated += 1
            else:
                skipped += 1
        if n % 500 == 0:
            db.flush()
    db.flush()

    model_added, model_status = 0, "not_requested"
    if classify and new_tenders:
        classifier, status = get_classifier()
        if classifier is None:
            model_status = f"unavailable: {status.error}"
        else:
            model_added = add_model_labels(db, new_tenders, classifier)
            model_status = "ok"

    batch.inserted, batch.updated, batch.skipped = inserted, updated, skipped
    log_admin(
        db,
        actor.id if actor else None,
        "dataset_imported",
        f"Imported {parsed.file_name}: {inserted} new, {updated} updated, {skipped} unchanged, {len(parsed.invalid_rows)} invalid rows",
    )
    db.commit()
    logger.info("csv import finished", extra={"batch_id": batch.id, "inserted": inserted, "updated": updated, "skipped": skipped})
    return CsvImportResult(
        batch_id=batch.id,
        inserted=inserted,
        updated=updated,
        skipped=skipped,
        invalid_rows=len(parsed.invalid_rows),
        title_conflicts=parsed.title_conflicts,
        model_labels_added=model_added,
        model_status=model_status,
    )
