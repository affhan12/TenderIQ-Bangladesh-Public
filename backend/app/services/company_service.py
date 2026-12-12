"""Company profile, projects, financials, credentials and supporting documents."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import BinaryIO

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError, PayloadTooLargeError, ValidationAppError
from app.domain.constants import CREDENTIAL_FOR_PURPOSE, FilePurpose
from app.models import Company, CompanyCredential, CompanyDocument, CompanyDomain, CompanyFinancial, CompanyProject, User
from app.schemas.company import (
    CompanyCredentialIn,
    CompanyCredentialOut,
    CompanyDetailsUpdate,
    CompanyFileOut,
    CompanyFinancialIn,
    CompanyFinancialOut,
    CompanyOut,
    CompanyProjectIn,
    CompanyProjectOut,
)

from .activity import log_company, short
from .storage import FileTooLargeError, Storage
from .verification_service import status_of

logger = logging.getLogger(__name__)

ALLOWED_DOCUMENT_TYPES: dict[str, tuple[str, tuple[bytes, ...]]] = {
    ".pdf": ("application/pdf", (b"%PDF-",)),
    ".png": ("image/png", (b"\x89PNG\r\n\x1a\n",)),
    ".jpg": ("image/jpeg", (b"\xff\xd8\xff",)),
    ".jpeg": ("image/jpeg", (b"\xff\xd8\xff",)),
}


def profile_gaps(c: Company) -> list[str]:
    gaps: list[str] = []
    if not c.legal_name.strip():
        gaps.append("Legal name")
    if not c.company_type:
        gaps.append("Company type")
    if not c.district:
        gaps.append("District")
    if not c.year_established:
        gaps.append("Year established")
    if not c.domains:
        gaps.append("Business domains")
    if not c.projects:
        gaps.append("Past projects")
    if not c.financials:
        gaps.append("Financial information")
    if not c.credentials:
        gaps.append("Licences and certifications")
    return gaps


def refresh_profile_status(c: Company) -> None:
    c.profile_status = "complete" if not profile_gaps(c) else "incomplete"


def uploaded_purposes(c: Company) -> set[str]:
    """Document types with a copy that the administrator has not rejected."""
    return {d.file_purpose for d in c.documents if d.review_status != "rejected"}


def to_out(c: Company) -> CompanyOut:
    purposes = uploaded_purposes(c)
    proof_types = {CREDENTIAL_FOR_PURPOSE[FilePurpose(p)].value for p in purposes if FilePurpose(p) in CREDENTIAL_FOR_PURPOSE}
    return CompanyOut(
        id=c.id,
        legal_name=c.legal_name,
        company_type=c.company_type,
        district=c.district,
        year_established=c.year_established,
        profile_status=c.profile_status,
        domains=[d.domain for d in c.domains],
        projects=[CompanyProjectOut(id=p.id, title=p.title, domain_id=p.domain, contract_value_bdt=float(p.contract_value_bdt), end_date=p.end_date) for p in c.projects],
        financials=[
            CompanyFinancialOut(id=f.id, fiscal_year=f.fiscal_year, turnover_bdt=float(f.turnover_bdt), liquid_assets_bdt=float(f.liquid_assets_bdt), data_status=f.data_status) for f in c.financials
        ],
        credentials=[
            CompanyCredentialOut(
                id=x.id,
                credential_type=x.credential_type,
                name=x.name,
                issue_date=x.issue_date,
                expiry_date=x.expiry_date,
                proof_status="uploaded" if x.credential_type in proof_types else "self_reported",
            )
            for x in c.credentials
        ],
        verification=status_of(c),
    )


def get_company(db: Session, company_id: int) -> Company:
    company = db.get(Company, company_id)
    if company is None:
        raise NotFoundError("Company not found.")
    return company


def _commit_profile(db: Session, c: Company, actor: User, message: str) -> CompanyOut:
    db.flush()
    db.refresh(c)
    refresh_profile_status(c)
    log_company(db, c.id, actor.id, "profile_updated", message)
    db.commit()
    db.refresh(c)
    return to_out(c)


def update_details(db: Session, c: Company, actor: User, data: CompanyDetailsUpdate) -> CompanyOut:
    c.legal_name = data.legal_name
    c.company_type = data.company_type
    c.district = data.district
    c.year_established = data.year_established
    current = {d.domain for d in c.domains}
    wanted = set(data.domains)
    c.domains = [d for d in c.domains if d.domain in wanted] + [CompanyDomain(company_id=c.id, domain=d) for d in sorted(wanted - current)]
    return _commit_profile(db, c, actor, "Company details updated")


def add_project(db: Session, c: Company, actor: User, data: CompanyProjectIn) -> CompanyOut:
    c.projects.append(CompanyProject(title=data.title.strip(), domain=data.domain_id, contract_value_bdt=data.contract_value_bdt, end_date=data.end_date))
    return _commit_profile(db, c, actor, f"Added past project: {short(data.title, 50)}")


def add_financial(db: Session, c: Company, actor: User, data: CompanyFinancialIn) -> CompanyOut:
    if any(f.fiscal_year == data.fiscal_year for f in c.financials):
        raise ConflictError(f"Fiscal year {data.fiscal_year} already exists.")
    c.financials.append(CompanyFinancial(fiscal_year=data.fiscal_year, turnover_bdt=data.turnover_bdt, liquid_assets_bdt=data.liquid_assets_bdt))
    try:
        return _commit_profile(db, c, actor, f"Added financial information for FY {data.fiscal_year}")
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(f"Fiscal year {data.fiscal_year} already exists.") from exc


def add_credential(db: Session, c: Company, actor: User, data: CompanyCredentialIn) -> CompanyOut:
    c.credentials.append(CompanyCredential(credential_type=data.credential_type.value, name=data.name.strip(), issue_date=data.issue_date, expiry_date=data.expiry_date))
    return _commit_profile(db, c, actor, f"Added credential: {short(data.name, 50)}")


def remove_child(db: Session, c: Company, actor: User, kind: str, item_id: int) -> CompanyOut:
    collections = {"project": c.projects, "financial": c.financials, "credential": c.credentials}
    items = collections[kind]
    target = next((x for x in items if x.id == item_id), None)
    if target is None:
        raise NotFoundError(f"{kind.capitalize()} not found.")
    items.remove(target)
    return _commit_profile(db, c, actor, f"Removed a {kind}")


# ----------------------------------------------------------------------------- documents


def file_out(d: CompanyDocument) -> CompanyFileOut:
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


def list_documents(db: Session, c: Company) -> list[CompanyFileOut]:
    rows = db.scalars(select(CompanyDocument).where(CompanyDocument.company_id == c.id).order_by(CompanyDocument.uploaded_at.desc(), CompanyDocument.id.desc()))
    return [file_out(d) for d in rows]


def safe_filename(name: str | None) -> str:
    base = Path(name or "document").name.replace("\x00", "")
    return base[:200] or "document"


def upload_document(db: Session, c: Company, actor: User, stream: BinaryIO, filename: str | None, purpose: str, storage: Storage, settings: Settings) -> CompanyFileOut:
    try:
        file_purpose = FilePurpose(purpose)
    except ValueError as exc:
        raise ValidationAppError("Unknown document type (file_purpose).") from exc
    name = safe_filename(filename)
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_DOCUMENT_TYPES:
        raise ValidationAppError("Unsupported file type. Allowed: PDF, JPG, PNG.", code="unsupported_file_type")
    content_type, magics = ALLOWED_DOCUMENT_TYPES[ext]
    try:
        stored = storage.save_stream(stream, f"company_documents/{c.id}", ext, settings.max_company_document_mb * 1024 * 1024)
    except FileTooLargeError as exc:
        raise PayloadTooLargeError(str(exc)) from exc
    if stored.size_bytes == 0 or not any(stored.head.startswith(m) for m in magics):
        storage.delete(stored.key)
        raise ValidationAppError("The file content does not match its extension or is empty.", code="file_content_mismatch")
    doc = CompanyDocument(
        company_id=c.id,
        file_purpose=file_purpose.value,
        original_filename=name,
        content_type=content_type,
        size_bytes=stored.size_bytes,
        sha256=stored.sha256,
        storage_key=stored.key,
        uploaded_by=actor.id,
    )
    db.add(doc)
    log_company(db, c.id, actor.id, "document_uploaded", f"Uploaded document: {short(name, 60)}")
    db.commit()
    db.refresh(doc)
    return file_out(doc)


def get_document(db: Session, c: Company, doc_id: int) -> CompanyDocument:
    doc = db.get(CompanyDocument, doc_id)
    if doc is None or doc.company_id != c.id:
        raise NotFoundError("Document not found.")
    return doc


def delete_document(db: Session, c: Company, actor: User, doc_id: int, storage: Storage) -> None:
    doc = get_document(db, c, doc_id)
    key, name = doc.storage_key, doc.original_filename
    db.delete(doc)
    log_company(db, c.id, actor.id, "document_deleted", f"Deleted document: {short(name, 60)}")
    db.commit()
    try:
        storage.delete(key)
    except OSError:
        logger.warning("could not delete stored file", extra={"document_id": doc_id})
