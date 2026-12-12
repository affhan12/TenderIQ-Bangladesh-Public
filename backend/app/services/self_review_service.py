"""Company self-review: a company uploads the tender PDF, reviews the extracted requirements for its own
check (labelled "self-reviewed"), and can ask the administrator to review the tender for everyone.

The PDF and its proposals go to the administrator's normal review queue. A company's decisions are
stored per company and are never shown to other companies or used for their checks.
"""

from __future__ import annotations

from typing import BinaryIO

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ConflictError, ValidationAppError
from app.domain.constants import MONEY_REQUIREMENTS, DocumentStatus, RequirementSetStatus, RequirementType
from app.models import Company, CompanyRequirementReview, ReviewRequest, Tender, TenderDocument, User
from app.schemas.admin import TenderDocumentOut
from app.schemas.match import ReviewRequestRow, SelfReviewIn, SelfReviewItem, SelfReviewOut

from .activity import log_company, short
from .match_service import availability, self_review_ready, self_review_rows
from .requirement_service import upload_tender_pdf
from .storage import Storage
from .tender_service import get_tender, tender_status, to_brief


def _needs_value(req_type: str) -> bool:
    rtype = RequirementType(req_type)
    return rtype in MONEY_REQUIREMENTS or rtype == RequirementType.EXPERIENCE_YEARS


def _latest_document(db: Session, tender: Tender) -> TenderDocument | None:
    return db.scalar(select(TenderDocument).where(TenderDocument.tender_id == tender.id).order_by(TenderDocument.version_no.desc()))


def get_review(db: Session, company: Company, tender_id: int | str) -> SelfReviewOut:
    tender = get_tender(db, tender_id)
    doc = _latest_document(db, tender)
    rows = self_review_rows(db, company, tender)
    requested = db.scalar(select(ReviewRequest.id).where(ReviewRequest.company_id == company.id, ReviewRequest.tender_id == tender.id)) is not None
    return SelfReviewOut(
        tender_id=tender.id,
        document_status=doc.status if doc else None,
        document_error=doc.error_message if doc and doc.status == DocumentStatus.FAILED.value else None,
        admin_complete=tender.requirement_set_status == RequirementSetStatus.COMPLETE.value,
        requested=requested,
        items=[
            SelfReviewItem(
                requirement_id=r.id,
                req_type=r.req_type,
                label=r.label,
                value_num=float(r.value_num) if r.value_num is not None else None,
                source_page=r.source_page,
                source_text=r.source_text,
                mandatory=r.mandatory,
                admin_status=r.review_status,
                decision=rv.decision if rv else None,
                company_value=float(rv.value_num) if rv and rv.value_num is not None else None,
                needs_value=_needs_value(r.req_type) and r.value_num is None,
            )
            for r, rv in rows
        ],
        ready=self_review_ready(rows),
    )


def save_review(db: Session, company: Company, actor: User, tender_id: int | str, body: SelfReviewIn) -> SelfReviewOut:
    tender = get_tender(db, tender_id)
    reqs = {r.id: r for r, _ in self_review_rows(db, company, tender)}
    existing = {rv.requirement_id: rv for _, rv in self_review_rows(db, company, tender) if rv is not None}
    for item in body.items:
        try:
            rid = int(item.requirement_id)
        except ValueError as exc:
            raise ValidationAppError("Unknown requirement.") from exc
        r = reqs.get(rid)
        if r is None:
            raise ValidationAppError("This requirement does not belong to the tender.")
        if item.decision == "approved" and _needs_value(r.req_type) and r.value_num is None and item.value_num is None:
            raise ValidationAppError(f"Enter the amount for “{short(r.label, 60)}” before approving it.")
        rv = existing.get(rid) or CompanyRequirementReview(company_id=company.id, requirement_id=rid)
        rv.decision = item.decision
        rv.value_num = item.value_num
        db.add(rv)
    log_company(db, company.id, actor.id, "requirements_self_reviewed", f"Reviewed requirements myself: {short(tender.canonical_title, 60)}")
    db.commit()
    return get_review(db, company, tender.id)


def upload_pdf(db: Session, company: Company, actor: User, tender_id: int | str, stream: BinaryIO, filename: str | None, storage: Storage, settings: Settings) -> TenderDocumentOut:
    """A company uploads the tender notice PDF. Extraction runs as usual and the proposals go to the
    administrator's review queue; the company can review them for its own check meanwhile."""
    tender = get_tender(db, tender_id)
    avail = availability(db, tender)
    if avail.reason in ("out_of_scope_domain", "tender_closed"):
        raise ConflictError(avail.message or "This tender cannot be checked.", code=avail.reason)
    if tender.requirement_set_status == RequirementSetStatus.COMPLETE.value:
        raise ConflictError("The administrator has already reviewed this tender's requirements; run the eligibility check.", code="already_reviewed")
    busy = db.scalar(
        select(func.count(TenderDocument.id)).where(TenderDocument.tender_id == tender.id, TenderDocument.status.in_([DocumentStatus.UPLOADED.value, DocumentStatus.EXTRACTING.value]))
    )
    if busy:
        raise ConflictError("A PDF for this tender is already being read. Try again in a minute.", code="extraction_running")
    out = upload_tender_pdf(db, tender.id, actor, stream, filename, storage, settings)
    log_company(db, company.id, actor.id, "tender_pdf_uploaded", f"Uploaded the tender PDF: {short(tender.canonical_title, 60)}")
    _add_request(db, company, tender)
    db.commit()
    return out


def _add_request(db: Session, company: Company, tender: Tender) -> None:
    if db.scalar(select(ReviewRequest.id).where(ReviewRequest.company_id == company.id, ReviewRequest.tender_id == tender.id)) is None:
        db.add(ReviewRequest(company_id=company.id, tender_id=tender.id))


def request_review(db: Session, company: Company, actor: User, tender_id: int | str) -> SelfReviewOut:
    tender = get_tender(db, tender_id)
    if tender_status(tender) == "closed":
        raise ConflictError("This tender has closed.", code="tender_closed")
    _add_request(db, company, tender)
    log_company(db, company.id, actor.id, "review_requested", f"Asked the administrator to review: {short(tender.canonical_title, 60)}")
    try:
        db.commit()
    except IntegrityError:  # double click
        db.rollback()
    return get_review(db, company, tender.id)


def list_requests(db: Session, limit: int = 50) -> list[ReviewRequestRow]:
    """Open tenders companies asked about whose requirement set is not complete yet (most requested first)."""
    rows = db.execute(
        select(Tender, func.count(ReviewRequest.id), func.max(ReviewRequest.created_at))
        .join(ReviewRequest, ReviewRequest.tender_id == Tender.id)
        .where(Tender.requirement_set_status != RequirementSetStatus.COMPLETE.value)
        .group_by(Tender.id)
        .order_by(func.count(ReviewRequest.id).desc(), func.max(ReviewRequest.created_at).desc())
        .limit(limit)
    ).all()
    has_doc = set(db.scalars(select(TenderDocument.tender_id).where(TenderDocument.tender_id.in_([t.id for t, _, _ in rows])))) if rows else set()
    return [
        ReviewRequestRow(tender=to_brief(t), requests=n, latest_request_at=latest, requirement_set_status=t.requirement_set_status, has_document=t.id in has_doc)
        for t, n, latest in rows
        if tender_status(t) == "open"
    ]
