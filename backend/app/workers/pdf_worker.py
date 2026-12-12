"""PDF extraction worker.

Run with ``python -m app.cli worker`` (loop) or ``python -m app.cli worker --once``.
It claims queued jobs, extracts text (pdfplumber, with Tesseract OCR for image-only
pages) and stores *proposed* requirements. It never approves requirements and never
changes eligibility results. Uploaded files are only parsed as PDFs, never executed.
"""

from __future__ import annotations

import logging
import signal
import time

from app.core.config import Settings, get_settings
from app.core.database import SessionLocal
from app.core.errors import NotFoundError
from app.domain.constants import DocumentStatus
from app.models import TenderDocument
from app.pdf.extractor import PdfExtractionError
from app.services import job_service, requirement_service
from app.services.storage import get_storage

logger = logging.getLogger("tenderiq.worker")
_stop = False


def _handle_stop(_signum: int, _frame: object) -> None:
    global _stop  # noqa: PLW0603
    _stop = True
    logger.info("stop requested; finishing current job")


def run_one(settings: Settings | None = None, session_factory=SessionLocal) -> bool:  # type: ignore[no-untyped-def]
    """Process at most one job. Returns True when a job was claimed."""
    settings = settings or get_settings()
    storage = get_storage()
    with session_factory() as db:
        job = job_service.claim_next(db)
        if job is None:
            return False
        logger.info("job claimed", extra={"job_id": job.id, "document_id": job.document_id, "attempt": job.attempts})
        try:
            if job.document_id is None:
                raise NotFoundError("Job has no document.")
            count = requirement_service.process_document(db, job.document_id, storage, settings)
        except (PdfExtractionError, NotFoundError, FileNotFoundError) as exc:
            db.rollback()
            job_service.mark_failed(db, job, str(exc), retryable=False)
            logger.warning("job failed (not retryable)", extra={"job_id": job.id, "error": str(exc)})
        except Exception as exc:
            db.rollback()
            requeued = job_service.mark_failed(db, job, f"{type(exc).__name__}: {exc}", retryable=True)
            if not requeued and job.document_id:
                doc = db.get(TenderDocument, job.document_id)
                if doc is not None:
                    doc.status = DocumentStatus.FAILED.value
                    doc.error_message = "Extraction failed after several attempts."
                    db.commit()
            logger.exception("job error", extra={"job_id": job.id, "requeued": requeued})
        else:
            job_service.mark_succeeded(db, job)
            logger.info("job done", extra={"job_id": job.id, "proposed": count})
        return True


def run_forever(settings: Settings | None = None) -> None:
    settings = settings or get_settings()
    signal.signal(signal.SIGINT, _handle_stop)
    signal.signal(signal.SIGTERM, _handle_stop)
    with SessionLocal() as db:
        n = job_service.requeue_stale(db)
        if n:
            logger.info("re-queued stale jobs", extra={"count": n})
    logger.info("worker started", extra={"poll_seconds": settings.worker_poll_seconds})
    while not _stop:
        if not run_one(settings):
            time.sleep(settings.worker_poll_seconds)
