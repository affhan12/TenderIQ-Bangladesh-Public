from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, File, Query, Response, UploadFile
from fastapi.responses import FileResponse

from app.api.deps import AdminUser, DbDep, SettingsDep, StorageDep
from app.core.errors import ConflictError, PayloadTooLargeError, ValidationAppError
from app.domain.constants import RequirementSetStatus
from app.domain.csv_import import parse_tender_csv
from app.schemas.admin import (
    AdminDashboardOut,
    CompanyUserRow,
    CsvImportResult,
    CsvPreviewOut,
    JobOut,
    RequirementCreate,
    RequirementOut,
    RequirementUpdate,
    TenderDocumentOut,
    TenderDomainUpdate,
    TenderStatisticsOut,
    UserStatusUpdate,
)
from app.schemas.common import ActivityOut, Paginated
from app.schemas.tender import TenderOut
from app.schemas.engagement import LabelAuditIn, LabelAuditItem, LabelAuditSummary
from app.schemas.company import CompanyVerificationRow, DocumentReviewIn
from app.schemas.match import ReviewRequestRow
from app.services import admin_service, dashboard_service, import_service, label_audit_service, requirement_service, self_review_service, tender_service, verification_service

router = APIRouter(prefix="/api/admin", tags=["admin"])

CSV_CHUNK = 1 << 20


def _read_csv(upload: UploadFile, max_mb: int) -> bytes:
    name = (upload.filename or "").lower()
    if not name.endswith(".csv"):
        raise ValidationAppError("Upload a .csv file.", code="unsupported_file_type")
    limit = max_mb * 1024 * 1024
    chunks: list[bytes] = []
    size = 0
    while chunk := upload.file.read(CSV_CHUNK):
        size += len(chunk)
        if size > limit:
            raise PayloadTooLargeError(f"CSV files are limited to {max_mb} MB.")
        chunks.append(chunk)
    if not size:
        raise ValidationAppError("The CSV file is empty.")
    return b"".join(chunks)


# ---------------------------------------------------------------- dashboard & stats


@router.get("/dashboard", response_model=AdminDashboardOut)
def dashboard(_admin: AdminUser, db: DbDep) -> AdminDashboardOut:
    return dashboard_service.admin_dashboard(db)


@router.get("/statistics", response_model=TenderStatisticsOut)
def statistics(_admin: AdminUser, db: DbDep) -> TenderStatisticsOut:
    return dashboard_service.statistics(db)


@router.get("/activities", response_model=list[ActivityOut])
def activities(_admin: AdminUser, db: DbDep, limit: Annotated[int, Query(ge=1, le=200)] = 50) -> list[ActivityOut]:
    return dashboard_service.admin_activities(db, limit)


# ------------------------------------------------------------------------- tenders


@router.get("/tenders", response_model=Paginated[TenderOut])
def admin_tenders(
    _admin: AdminUser,
    db: DbDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    requirement_set_status: Annotated[str | None, Query(alias="requirementSetStatus")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=tender_service.MAX_PAGE_SIZE)] = 20,
    sort: Literal["closing_soon", "closing_asc", "closing_desc", "published_desc"] = "closing_soon",
) -> Paginated[TenderOut]:
    if requirement_set_status and requirement_set_status not in {s.value for s in RequirementSetStatus}:
        raise ValidationAppError("Unknown requirement set status.")
    return tender_service.list_tenders(db, sort=sort, page=page, page_size=page_size, q=q or None, requirement_set_status=requirement_set_status or None)


@router.patch("/tenders/{tender_id}", response_model=TenderOut)
def correct_domain(tender_id: str, body: TenderDomainUpdate, admin: AdminUser, db: DbDep) -> TenderOut:
    """Set the administrator domain label (overrides portal and model labels for filtering and matching)."""
    return admin_service.set_tender_domain(db, tender_id, body.domain, admin)


# ---------------------------------------------------------------------- CSV import


@router.post("/imports/preview", response_model=CsvPreviewOut)
def preview_import(_admin: AdminUser, db: DbDep, settings: SettingsDep, file: Annotated[UploadFile, File()]) -> CsvPreviewOut:
    """Validate a CSV and report duplicates, conflicts and invalid rows. Writes nothing."""
    parsed = parse_tender_csv(_read_csv(file, settings.max_import_csv_mb), file.filename or "import.csv")
    return import_service.preview(db, parsed)


@router.post("/imports", response_model=CsvImportResult, status_code=201)
def run_import(
    admin: AdminUser,
    db: DbDep,
    settings: SettingsDep,
    file: Annotated[UploadFile, File()],
    allow_reimport: Annotated[bool, Query(alias="allowReimport")] = False,
) -> CsvImportResult:
    """Import new tenders. Existing tenders are never overwritten; every source row is kept for provenance.
    Importing the exact same file twice is refused unless ``allowReimport=true``."""
    parsed = parse_tender_csv(_read_csv(file, settings.max_import_csv_mb), file.filename or "import.csv")
    if not allow_reimport and import_service.preview(db, parsed).already_imported_file:
        raise ConflictError("This exact file has already been imported.", code="file_already_imported")
    return import_service.run_import(db, parsed, admin)


# -------------------------------------------------------- tender PDFs & requirements


@router.get("/tenders/{tender_id}/documents", response_model=list[TenderDocumentOut])
def list_documents(tender_id: str, _admin: AdminUser, db: DbDep) -> list[TenderDocumentOut]:
    return requirement_service.list_documents(db, tender_id)


@router.post("/tenders/{tender_id}/documents", response_model=TenderDocumentOut, status_code=201)
def upload_document(tender_id: str, admin: AdminUser, db: DbDep, storage: StorageDep, settings: SettingsDep, file: Annotated[UploadFile, File()]) -> TenderDocumentOut:
    """Store a tender PDF privately and queue extraction. Extraction only proposes requirements."""
    return requirement_service.upload_tender_pdf(db, tender_id, admin, file.file, file.filename, storage, settings)


@router.get("/requirement-reviews", response_model=list[TenderOut])
def review_queue(_admin: AdminUser, db: DbDep) -> list[TenderOut]:
    tenders = requirement_service.review_queue(db)
    counts = tender_service.variant_counts(db, [t.id for t in tenders])
    return [tender_service.to_out(t, counts.get(t.id, 1)) for t in tenders]


@router.get("/tenders/{tender_id}/requirements", response_model=list[RequirementOut])
def list_requirements(tender_id: str, _admin: AdminUser, db: DbDep) -> list[RequirementOut]:
    return requirement_service.list_requirements(db, tender_id)


@router.post("/tenders/{tender_id}/requirements", response_model=RequirementOut, status_code=201)
def add_requirement(tender_id: str, body: RequirementCreate, admin: AdminUser, db: DbDep) -> RequirementOut:
    """Add a requirement manually (recorded as reviewed by this administrator)."""
    return requirement_service.add_requirement(db, tender_id, admin, body)


@router.patch("/requirements/{requirement_id}", response_model=RequirementOut)
def update_requirement(requirement_id: int, body: RequirementUpdate, admin: AdminUser, db: DbDep) -> RequirementOut:
    return requirement_service.update_requirement(db, requirement_id, admin, body)


@router.post("/tenders/{tender_id}/requirements/complete", response_model=TenderOut)
def complete_requirements(tender_id: str, admin: AdminUser, db: DbDep) -> TenderOut:
    tender = requirement_service.complete_set(db, tender_id, admin)
    return tender_service.to_out(tender, tender_service.variant_counts(db, [tender.id]).get(tender.id, 1))


# -------------------------------------------------------------------- users & jobs


@router.get("/users", response_model=list[CompanyUserRow])
def users(_admin: AdminUser, db: DbDep) -> list[CompanyUserRow]:
    return admin_service.list_company_users(db)


@router.patch("/users/{user_id}", response_model=CompanyUserRow)
def set_user_status(user_id: int, body: UserStatusUpdate, admin: AdminUser, db: DbDep) -> CompanyUserRow:
    return admin_service.set_user_active(db, user_id, body.is_active, admin)


@router.get("/jobs", response_model=list[JobOut])
def jobs(_admin: AdminUser, db: DbDep, status: str | None = None) -> list[JobOut]:
    return admin_service.list_jobs(db, status)


@router.post("/jobs/{job_id}/retry", response_model=JobOut)
def retry(job_id: int, admin: AdminUser, db: DbDep) -> JobOut:
    return admin_service.retry_job(db, job_id, admin)


@router.get("/label-audit/next", response_model=list[LabelAuditItem])
def label_audit_next(
    _admin: AdminUser,
    db: DbDep,
    count: Annotated[int, Query(ge=1, le=50)] = 10,
    source: Literal["rule", "portal", "any"] = "rule",
) -> list[LabelAuditItem]:
    """Random tenders for a blind label check (the system's domains are not included)."""
    return label_audit_service.next_items(db, count, source)


@router.post("/label-audit", status_code=204)
def label_audit_submit(body: LabelAuditIn, admin: AdminUser, db: DbDep) -> Response:
    label_audit_service.submit(db, admin, body.tender_id, body.domains)
    return Response(status_code=204)


@router.get("/label-audit/summary", response_model=LabelAuditSummary)
def label_audit_summary(_admin: AdminUser, db: DbDep) -> LabelAuditSummary:
    return label_audit_service.summary(db)


@router.get("/review-requests", response_model=list[ReviewRequestRow])
def review_requests(_admin: AdminUser, db: DbDep) -> list[ReviewRequestRow]:
    """Open tenders companies asked to have reviewed (or uploaded a PDF for), most requested first."""
    return self_review_service.list_requests(db)


# --------------------------------------------------------------------------- company verification


@router.get("/company-verification", response_model=list[CompanyVerificationRow])
def company_verification(_admin: AdminUser, db: DbDep, status: Literal["pending", "rejected", "unverified", "verified"] | None = None) -> list[CompanyVerificationRow]:
    """Companies with their trade licence / TIN / VAT documents; waiting ones first."""
    return verification_service.list_companies(db, status)


@router.post("/company-documents/{doc_id}/review", response_model=CompanyVerificationRow)
def review_company_document(doc_id: int, body: DocumentReviewIn, admin: AdminUser, db: DbDep, settings: SettingsDep) -> CompanyVerificationRow:
    """Approve or reject one company document (a reason is required when rejecting). The company is e-mailed."""
    return verification_service.review_document(db, admin, doc_id, body.decision, body.note, settings)


@router.get("/company-documents/{doc_id}/download")
def download_company_document(doc_id: int, _admin: AdminUser, db: DbDep, storage: StorageDep) -> FileResponse:
    doc = verification_service.get_document(db, doc_id)
    return FileResponse(storage.path_for(doc.storage_key), media_type=doc.content_type, filename=doc.original_filename, headers={"Cache-Control": "private, no-store"})

