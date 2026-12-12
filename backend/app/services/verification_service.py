"""Company verification: an administrator checks the trade licence and TIN certificate a company
uploads. Until both are approved the company can only browse (see ``require_company_verification``).
"""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import mailer
from app.core.config import Settings
from app.core.errors import NotFoundError, PermissionDeniedError, ValidationAppError
from app.domain.constants import FilePurpose
from app.domain.dates import utcnow
from app.models import Company, CompanyDocument, User
from app.schemas.company import CompanyFileOut, CompanyVerificationOut, CompanyVerificationRow, RequiredDocumentState

from .activity import log_admin, log_company, short

logger = logging.getLogger(__name__)

#: Documents an administrator must approve before a company is verified (VAT is optional).
REQUIRED: tuple[tuple[FilePurpose, str], ...] = ((FilePurpose.TRADE_LICENCE, "Trade licence"), (FilePurpose.TAX_CERTIFICATE, "TIN / tax certificate"))
#: Document types an administrator reviews (others, e.g. project certificates, are not reviewed).
REVIEWED_PURPOSES = {FilePurpose.TRADE_LICENCE.value, FilePurpose.TAX_CERTIFICATE.value, FilePurpose.VAT_REGISTRATION.value}

MESSAGES = {
    "verified": "Your company is verified. All features are available.",
    "pending": "Your documents are waiting for the administrator's review. Until then you can browse tenders and complete your profile.",
    "rejected": "A document was rejected. Upload a correct copy under Documents.",
    "unverified": "Upload your trade licence and TIN certificate under Documents. An administrator verifies them before you can check eligibility or track tenders.",
}


def _newest(docs: list[CompanyDocument], purpose: str) -> CompanyDocument | None:
    found = [d for d in docs if d.file_purpose == purpose]
    return max(found, key=lambda d: (d.uploaded_at, d.id)) if found else None


def status_of(company: Company) -> CompanyVerificationOut:
    required = []
    for purpose, label in REQUIRED:
        doc = _newest(list(company.documents), purpose.value)
        state = "missing" if doc is None else doc.review_status
        required.append(RequiredDocumentState(purpose=purpose.value, label=label, state=state, note=doc.review_note if doc is not None and state == "rejected" else None))
    states = {r.state for r in required}
    if states == {"approved"}:
        status = "verified"
    elif "rejected" in states:
        status = "rejected"
    elif "missing" in states:
        status = "unverified"
    else:
        status = "pending"
    return CompanyVerificationOut(status=status, required=required, message=MESSAGES[status])


def is_verified(company: Company, settings: Settings) -> bool:
    return not settings.require_company_verification or status_of(company).status == "verified"


def ensure_verified(company: Company, settings: Settings) -> None:
    if not is_verified(company, settings):
        raise PermissionDeniedError(
            "Your company is not verified yet. Upload your trade licence and TIN certificate under Documents; an administrator will review them.",
            code="company_not_verified",
        )


def _file_out(d: CompanyDocument) -> CompanyFileOut:
    return CompanyFileOut(
        id=d.id,
        file_purpose=d.file_purpose,
        file_name=d.original_filename,
        size_bytes=d.size_bytes,
        content_type=d.content_type,
        uploaded_at=d.uploaded_at,
        review_status=d.review_status,
        review_note=d.review_note,
        reviewed_at=d.reviewed_at,
    )


def list_companies(db: Session, status: str | None = None) -> list[CompanyVerificationRow]:
    """Companies with their verification state; waiting ones first."""
    rows = db.execute(select(Company, User.email).outerjoin(User, User.company_id == Company.id).order_by(Company.id.desc())).all()
    order = {"pending": 0, "rejected": 1, "unverified": 2, "verified": 3}
    out = []
    for company, email in rows:
        v = status_of(company)
        if status and v.status != status:
            continue
        docs = sorted((d for d in company.documents if d.file_purpose in REVIEWED_PURPOSES), key=lambda d: (d.uploaded_at, d.id), reverse=True)
        out.append(
            CompanyVerificationRow(
                company_id=company.id,
                legal_name=company.legal_name,
                company_type=company.company_type,
                district=company.district,
                email=email,
                registered_at=company.created_at,
                verification=v,
                documents=[_file_out(d) for d in docs],
            )
        )
    out.sort(key=lambda r: order.get(r.verification.status, 9))
    return out


def get_document(db: Session, doc_id: int) -> CompanyDocument:
    doc = db.get(CompanyDocument, doc_id)
    if doc is None:
        raise NotFoundError("Document not found.")
    return doc


def review_document(db: Session, admin: User, doc_id: int, decision: str, note: str | None, settings: Settings) -> CompanyVerificationRow:
    doc = get_document(db, doc_id)
    if doc.file_purpose not in REVIEWED_PURPOSES:
        raise ValidationAppError("Only trade licence, TIN and VAT documents are reviewed.")
    if decision == "rejected" and not (note or "").strip():
        raise ValidationAppError("Tell the company why the document is rejected.", code="note_required")
    company = db.get(Company, doc.company_id)
    assert company is not None
    before = status_of(company).status
    doc.review_status = decision
    doc.review_note = ((note or "").strip() or None) if decision == "rejected" else None
    doc.reviewed_by = admin.id
    doc.reviewed_at = utcnow()
    db.flush()
    db.refresh(company)
    after = status_of(company)
    label = dict((p.value, lbl) for p, lbl in REQUIRED).get(doc.file_purpose, "VAT registration")
    log_admin(db, admin.id, "document_reviewed", f"{label} of {short(company.legal_name, 40)} {decision}")
    log_company(db, company.id, admin.id, "document_reviewed", f"{label} {decision} by the administrator" + (f": {short(doc.review_note or '', 80)}" if decision == "rejected" else ""))
    db.commit()
    if company.user is not None and (decision == "rejected" or after.status != before):
        _notify(settings, company.user.email, company.legal_name, label, decision, doc.review_note, after)
    return next(r for r in list_companies(db) if int(r.company_id) == company.id)


def _notify(settings: Settings, email: str, name: str, label: str, decision: str, note: str | None, v: CompanyVerificationOut) -> None:
    base = settings.app_base_url.rstrip("/")
    if decision == "rejected":
        subject = f"TenderIQ: your {label} was not accepted"
        body = f"Hello {name},\n\nThe administrator could not accept your {label}.\nReason: {note}\n\nPlease upload a correct copy: {base}/app/documents\n"
    elif v.status == "verified":
        subject = "TenderIQ: your company is verified"
        body = f"Hello {name},\n\nYour trade licence and TIN certificate were approved. Your company is verified and all features are available.\n\n{base}/app\n"
    else:
        subject = f"TenderIQ: your {label} was approved"
        body = f"Hello {name},\n\nYour {label} was approved. {v.message}\n\n{base}/app/documents\n"
    try:
        mailer.send(settings, mailer.build(settings, email, subject, body), f"verification-{decision}")
    except mailer.MailError as exc:
        logger.warning("verification e-mail not sent", extra={"error": str(exc)})
