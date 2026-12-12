"""Administrator operations: domain corrections, company user management and job views."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationAppError
from app.domain.constants import DocumentStatus, DomainSource, JobStatus, RequirementSetStatus, UserRole
from app.domain.dates import utcnow
from app.models import Company, Job, TenderDocument, TenderDomain, User
from app.schemas.admin import CompanyUserRow, JobOut
from app.schemas.tender import TenderOut

from .activity import log_admin, log_company
from .auth_service import revoke_all
from .tender_service import get_tender, to_out, variant_counts


def set_tender_domain(db: Session, tender_id: int | str, domain: str, actor: User) -> TenderOut:
    """Record an administrator domain label. Admin labels replace earlier admin labels;
    portal and model labels are kept for provenance but no longer drive the effective domain."""
    tender = get_tender(db, tender_id)
    db.execute(delete(TenderDomain).where(TenderDomain.tender_id == tender.id, TenderDomain.source == DomainSource.ADMIN.value))
    db.add(TenderDomain(tender_id=tender.id, domain=domain, source=DomainSource.ADMIN.value, score=None, created_by=actor.id))
    log_admin(db, actor.id, "tender_updated", f"Domain for tender {tender.egp_tender_id} set to {domain}")
    db.commit()
    db.refresh(tender)
    return to_out(tender, variant_counts(db, [tender.id]).get(tender.id, 1))


def _row(user: User, company: Company) -> CompanyUserRow:
    return CompanyUserRow(
        user_id=user.id,
        email=user.email,
        is_active=user.is_active,
        created_at=user.created_at,
        company_id=company.id,
        company_name=company.legal_name,
        profile_status=company.profile_status,
    )


def list_company_users(db: Session) -> list[CompanyUserRow]:
    rows = (
        db.execute(select(User, Company).join(Company, Company.id == User.company_id).where(User.role == UserRole.COMPANY_USER.value).order_by(User.created_at.desc(), User.id.desc())).tuples().all()
    )
    return [_row(u, c) for u, c in rows]


def set_user_active(db: Session, user_id: int, is_active: bool, actor: User) -> CompanyUserRow:
    user = db.get(User, user_id)
    if user is None or user.role != UserRole.COMPANY_USER.value or user.company_id is None:
        raise NotFoundError("Company user not found.")
    if user.id == actor.id:
        raise ValidationAppError("You cannot change your own account status.")
    user.is_active = is_active
    if not is_active:
        revoke_all(db, user.id)  # existing sessions end at the next refresh / access-token expiry
    company = db.get(Company, user.company_id)
    assert company is not None
    word = "activated" if is_active else "deactivated"
    log_admin(db, actor.id, "user_status_changed", f"Company user {user.email} {word}")
    log_company(db, company.id, actor.id, "user_status_changed", f"Account {word} by an administrator")
    db.commit()
    return _row(user, company)


def job_out(job: Job) -> JobOut:
    return JobOut(
        id=job.id,
        job_type=job.job_type,
        status=job.status,
        document_id=job.document_id,
        attempts=job.attempts,
        last_error=job.last_error,
        created_at=job.created_at,
        finished_at=job.finished_at,
    )


def list_jobs(db: Session, status: str | None = None, limit: int = 100) -> list[JobOut]:
    stmt = select(Job).order_by(Job.id.desc()).limit(max(1, min(limit, 500)))
    if status:
        stmt = stmt.where(Job.status == status)
    return [job_out(j) for j in db.scalars(stmt)]


def retry_job(db: Session, job_id: int, actor: User) -> JobOut:
    job = db.get(Job, job_id)
    if job is None:
        raise NotFoundError("Job not found.")
    if job.status != JobStatus.FAILED.value:
        raise ValidationAppError("Only failed jobs can be retried.")
    job.status = JobStatus.QUEUED.value
    job.attempts = 0
    job.run_after = utcnow()
    job.finished_at = None
    if job.document_id:
        doc = db.get(TenderDocument, job.document_id)
        if doc is not None:
            doc.status = DocumentStatus.UPLOADED.value
            tender = get_tender(db, doc.tender_id)
            tender.requirement_set_status = RequirementSetStatus.EXTRACTING.value
    log_admin(db, actor.id, "job_retried", f"Job {job.id} re-queued")
    db.commit()
    return job_out(job)
