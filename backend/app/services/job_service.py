"""Database-backed job queue for long-running work (PDF extraction).

Workers claim jobs with ``SELECT … FOR UPDATE SKIP LOCKED`` on MySQL 8 so several
worker processes can run safely. Failed jobs are retried with back-off up to
``max_attempts``; jobs left "running" by a crashed worker are re-queued.
"""

from __future__ import annotations

import socket
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.domain.constants import JobStatus, JobType
from app.domain.dates import utcnow
from app.models import Job

STALE_AFTER = timedelta(minutes=30)
WORKER_ID = f"{socket.gethostname()[:40]}"


def enqueue_pdf_extraction(db: Session, document_id: int, max_attempts: int = 3) -> Job:
    job = Job(job_type=JobType.PDF_EXTRACTION.value, status=JobStatus.QUEUED.value, document_id=document_id, attempts=0, max_attempts=max_attempts, run_after=utcnow())
    db.add(job)
    return job


def requeue_stale(db: Session) -> int:
    cutoff = utcnow() - STALE_AFTER
    result = db.execute(update(Job).where(Job.status == JobStatus.RUNNING.value, Job.locked_at < cutoff).values(status=JobStatus.QUEUED.value, locked_by=None, locked_at=None))
    db.commit()
    return result.rowcount or 0


def claim_next(db: Session, worker_id: str = WORKER_ID) -> Job | None:
    stmt = select(Job).where(Job.status == JobStatus.QUEUED.value, Job.run_after <= utcnow()).order_by(Job.id).limit(1)
    if db.get_bind().dialect.name == "mysql":
        stmt = stmt.with_for_update(skip_locked=True)
    job = db.scalar(stmt)
    if job is None:
        db.rollback()
        return None
    job.status = JobStatus.RUNNING.value
    job.locked_by = worker_id
    job.locked_at = utcnow()
    job.started_at = job.started_at or utcnow()
    job.attempts += 1
    db.commit()
    return job


def mark_succeeded(db: Session, job: Job) -> None:
    job.status = JobStatus.SUCCEEDED.value
    job.finished_at = utcnow()
    job.locked_by = None
    job.last_error = None
    db.commit()


def mark_failed(db: Session, job: Job, error: str, retryable: bool) -> bool:
    """Record a failure. Returns True when the job was re-queued for another attempt."""
    job.last_error = error[:4000]
    job.locked_by = None
    if retryable and job.attempts < job.max_attempts:
        job.status = JobStatus.QUEUED.value
        job.run_after = utcnow() + timedelta(seconds=30 * 2 ** (job.attempts - 1))
        db.commit()
        return True
    job.status = JobStatus.FAILED.value
    job.finished_at = utcnow()
    db.commit()
    return False
