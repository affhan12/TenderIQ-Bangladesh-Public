"""Tender PDF upload, extraction processing and administrator requirement review."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import BinaryIO

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError, PayloadTooLargeError, ValidationAppError
from app.domain.constants import (
    MONEY_REQUIREMENTS,
    REVIEWED_STATUSES,
    DocumentStatus,
    RequirementSetStatus,
    RequirementType,
    ReviewStatus,
)
from app.domain.dates import utcnow
from app.domain.requirement_extraction import propose_requirements
from app.models import Job, Tender, TenderDocument, TenderDocumentPage, TenderRequirement, User
from app.pdf.extractor import PdfExtractionError, extract_pdf
from app.schemas.admin import RequirementCreate, RequirementOut, RequirementUpdate, TenderDocumentOut

from .activity import log_admin, short
from .job_service import enqueue_pdf_extraction
from .storage import FileTooLargeError, Storage
from .tender_service import get_tender

logger = logging.getLogger(__name__)


# ----------------------------------------------------------------------------- documents


def document_out(doc: TenderDocument, job_id: int | None = None) -> TenderDocumentOut:
    return TenderDocumentOut(
        id=doc.id,
        tender_id=doc.tender_id,
        version_no=doc.version_no,
        file_name=doc.original_filename,
        size_bytes=doc.size_bytes,
        status=doc.status,
        page_count=doc.page_count,
        extraction_method=doc.extraction_method,
        error_message=doc.error_message,
        uploaded_at=doc.uploaded_at,
        job_id=job_id,
    )


def list_documents(db: Session, tender_id: int | str) -> list[TenderDocumentOut]:
    tender = get_tender(db, tender_id)
    docs = db.scalars(select(TenderDocument).where(TenderDocument.tender_id == tender.id).order_by(TenderDocument.version_no.desc())).all()
    jobs = dict(db.execute(select(Job.document_id, func.max(Job.id)).where(Job.document_id.in_([d.id for d in docs])).group_by(Job.document_id)).tuples().all()) if docs else {}
    return [document_out(d, jobs.get(d.id)) for d in docs]


def upload_tender_pdf(db: Session, tender_id: int | str, actor: User, stream: BinaryIO, filename: str | None, storage: Storage, settings: Settings) -> TenderDocumentOut:
    tender = get_tender(db, tender_id)
    name = Path(filename or "tender.pdf").name[:200] or "tender.pdf"
    if Path(name).suffix.lower() != ".pdf":
        raise ValidationAppError("Only PDF files are accepted.", code="unsupported_file_type")
    try:
        stored = storage.save_stream(stream, f"tender_documents/{tender.id}", ".pdf", settings.max_tender_pdf_mb * 1024 * 1024)
    except FileTooLargeError as exc:
        raise PayloadTooLargeError(str(exc)) from exc
    if stored.size_bytes == 0 or not stored.head.lstrip().startswith(b"%PDF-"):
        storage.delete(stored.key)
        raise ValidationAppError("The file is not a valid PDF.", code="file_content_mismatch")
    version = (db.scalar(select(func.max(TenderDocument.version_no)).where(TenderDocument.tender_id == tender.id)) or 0) + 1
    doc = TenderDocument(
        tender_id=tender.id,
        version_no=version,
        original_filename=name,
        size_bytes=stored.size_bytes,
        sha256=stored.sha256,
        storage_key=stored.key,
        status=DocumentStatus.UPLOADED.value,
        uploaded_by=actor.id,
    )
    db.add(doc)
    db.flush()
    job = enqueue_pdf_extraction(db, doc.id, settings.job_max_attempts)
    tender.requirement_set_status = RequirementSetStatus.EXTRACTING.value
    log_admin(db, actor.id, "pdf_uploaded", f"Tender PDF uploaded for tender {tender.egp_tender_id} (v{version}); extraction queued")
    db.commit()
    db.refresh(doc)
    return document_out(doc, job.id)


def _settle_tender_status(db: Session, tender: Tender) -> None:
    """Derive the requirement-set status after extraction finishes or fails."""
    if tender.requirement_set_status == RequirementSetStatus.COMPLETE.value:
        proposed = db.scalar(select(func.count(TenderRequirement.id)).where(TenderRequirement.tender_id == tender.id, TenderRequirement.review_status == ReviewStatus.PROPOSED.value))
        if not proposed:
            return
    busy = db.scalar(select(func.count(TenderDocument.id)).where(TenderDocument.tender_id == tender.id, TenderDocument.status.in_([DocumentStatus.UPLOADED.value, DocumentStatus.EXTRACTING.value])))
    if busy:
        tender.requirement_set_status = RequirementSetStatus.EXTRACTING.value
        return
    extracted = db.scalar(select(func.count(TenderDocument.id)).where(TenderDocument.tender_id == tender.id, TenderDocument.status == DocumentStatus.EXTRACTED.value))
    has_reqs = db.scalar(select(func.count(TenderRequirement.id)).where(TenderRequirement.tender_id == tender.id))
    tender.requirement_set_status = (RequirementSetStatus.PENDING_REVIEW if (extracted or has_reqs) else RequirementSetStatus.NO_DOCUMENT).value


def process_document(db: Session, document_id: int, storage: Storage, settings: Settings) -> int:
    """Extract text and propose requirements for one document. Returns the number of proposals.

    Never approves anything: proposals are stored as ``proposed`` for administrator review.
    Raises PdfExtractionError for unreadable files (not retryable).
    """
    doc = db.get(TenderDocument, document_id)
    if doc is None:
        raise NotFoundError(f"Tender document {document_id} not found.")
    tender = get_tender(db, doc.tender_id)
    doc.status = DocumentStatus.EXTRACTING.value
    doc.error_message = None
    db.commit()
    try:
        result = extract_pdf(
            storage.path_for(doc.storage_key),
            ocr_enabled=settings.ocr_enabled,
            ocr_lang=settings.ocr_language,
            max_pages=settings.pdf_max_pages,
            tesseract_cmd=settings.tesseract_cmd,
        )
    except PdfExtractionError as exc:
        doc.status = DocumentStatus.FAILED.value
        doc.error_message = str(exc)[:1000]
        _settle_tender_status(db, tender)
        log_admin(db, None, "pdf_extraction_failed", f"Extraction failed for tender {tender.egp_tender_id} v{doc.version_no}: {short(str(exc), 120)}")
        db.commit()
        raise

    db.execute(delete(TenderDocumentPage).where(TenderDocumentPage.document_id == doc.id))
    db.add_all(TenderDocumentPage(document_id=doc.id, page_no=p.page_no, method=p.method, text=p.text) for p in result.pages)
    proposals = propose_requirements([(p.page_no, p.text) for p in result.pages])
    for prop in proposals:
        db.add(
            TenderRequirement(
                tender_id=tender.id,
                document_id=doc.id,
                req_type=prop.req_type.value,
                label=prop.label[:500],
                value_num=prop.value_num,
                source_page=prop.source_page,
                source_text=prop.source_text,
                mandatory=prop.mandatory,
                review_status=ReviewStatus.PROPOSED.value,
                extracted_by="rules",
            )
        )
    doc.status = DocumentStatus.EXTRACTED.value
    doc.page_count = result.page_count
    doc.extraction_method = result.method
    doc.extracted_at = utcnow()
    doc.error_message = "; ".join(result.warnings)[:1000] or None
    db.flush()
    _settle_tender_status(db, tender)
    if proposals and tender.requirement_set_status == RequirementSetStatus.COMPLETE.value:
        tender.requirement_set_status = RequirementSetStatus.PENDING_REVIEW.value
    log_admin(db, None, "requirements_proposed", f"{len(proposals)} requirement(s) proposed for tender {tender.egp_tender_id} v{doc.version_no} ({result.method})")
    db.commit()
    return len(proposals)


# --------------------------------------------------------------------------- review


def requirement_out(r: TenderRequirement) -> RequirementOut:
    return RequirementOut(
        id=r.id,
        tender_id=r.tender_id,
        document_id=r.document_id,
        req_type=r.req_type,
        label=r.label,
        value_num=float(r.value_num) if r.value_num is not None else None,
        source_page=r.source_page,
        source_text=r.source_text,
        mandatory=r.mandatory,
        review_status=r.review_status,
        reviewed_at=r.reviewed_at,
    )


def review_queue(db: Session) -> list[Tender]:
    statuses = [RequirementSetStatus.PENDING_REVIEW.value, RequirementSetStatus.EXTRACTING.value, RequirementSetStatus.COMPLETE.value]
    return list(db.scalars(select(Tender).where(Tender.requirement_set_status.in_(statuses)).order_by(Tender.updated_at.desc(), Tender.id.desc())))


def list_requirements(db: Session, tender_id: int | str) -> list[RequirementOut]:
    tender = get_tender(db, tender_id)
    rows = db.scalars(select(TenderRequirement).where(TenderRequirement.tender_id == tender.id).order_by(TenderRequirement.source_page, TenderRequirement.id))
    return [requirement_out(r) for r in rows]


def _reopen_if_complete(tender: Tender) -> None:
    if tender.requirement_set_status == RequirementSetStatus.COMPLETE.value:
        tender.requirement_set_status = RequirementSetStatus.PENDING_REVIEW.value


def _validate_value(req_type: str, value: object) -> None:
    rtype = RequirementType(req_type)
    if (rtype in MONEY_REQUIREMENTS or rtype == RequirementType.EXPERIENCE_YEARS) and value is None:
        raise ValidationAppError("This requirement type needs a numeric value (BDT amount or years).")


def update_requirement(db: Session, requirement_id: int, actor: User, data: RequirementUpdate) -> RequirementOut:
    r = db.get(TenderRequirement, requirement_id)
    if r is None:
        raise NotFoundError("Requirement not found.")
    tender = get_tender(db, r.tender_id)
    changed_content = False
    if data.label is not None and data.label.strip() != r.label:
        r.label = data.label.strip()
        changed_content = True
    if "value_num" in data.model_fields_set and data.value_num != r.value_num:
        r.value_num = data.value_num
        changed_content = True
    if data.mandatory is not None and data.mandatory != r.mandatory:
        r.mandatory = data.mandatory
        changed_content = True
    status = data.review_status
    if status == ReviewStatus.APPROVED and changed_content:
        status = ReviewStatus.EDITED  # an approval with changes is recorded as "edited"
    if status in REVIEWED_STATUSES:
        _validate_value(r.req_type, r.value_num)
    r.review_status = status.value
    r.reviewed_by = actor.id
    r.reviewed_at = utcnow()
    _reopen_if_complete(tender)
    log_admin(db, actor.id, "requirements_reviewed", f"Requirement {status.value} for tender {tender.egp_tender_id}: {short(r.label, 60)}")
    db.commit()
    db.refresh(r)
    return requirement_out(r)


def add_requirement(db: Session, tender_id: int | str, actor: User, data: RequirementCreate) -> RequirementOut:
    tender = get_tender(db, tender_id)
    try:
        rtype = RequirementType(data.req_type)
    except ValueError as exc:
        raise ValidationAppError("Unknown requirement type.") from exc
    _validate_value(rtype.value, data.value_num)
    r = TenderRequirement(
        tender_id=tender.id,
        document_id=None,
        req_type=rtype.value,
        label=data.label.strip(),
        value_num=data.value_num,
        source_page=data.source_page,
        source_text=data.source_text.strip(),
        mandatory=data.mandatory,
        review_status=ReviewStatus.EDITED.value,
        extracted_by="admin",
        reviewed_by=actor.id,
        reviewed_at=utcnow(),
    )
    db.add(r)
    _reopen_if_complete(tender)
    if tender.requirement_set_status == RequirementSetStatus.NO_DOCUMENT.value:
        tender.requirement_set_status = RequirementSetStatus.PENDING_REVIEW.value
    db.commit()
    db.refresh(r)
    return requirement_out(r)


def complete_set(db: Session, tender_id: int | str, actor: User) -> Tender:
    tender = get_tender(db, tender_id)
    counts = dict(db.execute(select(TenderRequirement.review_status, func.count()).where(TenderRequirement.tender_id == tender.id).group_by(TenderRequirement.review_status)).tuples().all())
    if counts.get(ReviewStatus.PROPOSED.value):
        raise ConflictError("Review every proposed requirement before marking the set complete.", code="proposed_remaining")
    if not (counts.get(ReviewStatus.APPROVED.value, 0) + counts.get(ReviewStatus.EDITED.value, 0)):
        raise ConflictError("At least one requirement must be approved before the set can be completed.", code="nothing_approved")
    busy = db.scalar(select(func.count(TenderDocument.id)).where(TenderDocument.tender_id == tender.id, TenderDocument.status.in_([DocumentStatus.UPLOADED.value, DocumentStatus.EXTRACTING.value])))
    if busy:
        raise ConflictError("A tender document is still being processed.", code="extraction_running")
    tender.requirement_set_status = RequirementSetStatus.COMPLETE.value
    log_admin(db, actor.id, "requirement_set_completed", f"Requirement set marked complete for tender {tender.egp_tender_id}")
    db.commit()
    db.refresh(tender)
    return tender
