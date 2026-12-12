from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, Form, Response, UploadFile
from fastapi.responses import FileResponse

from app.api.deps import CompanyUser, DbDep, OwnCompany, SettingsDep, StorageDep
from app.schemas.admin import CompanyDashboardOut
from app.schemas.company import CompanyCredentialIn, CompanyDetailsUpdate, CompanyFileOut, CompanyFinancialIn, CompanyOut, CompanyProjectIn
from app.schemas.engagement import NotificationSettings, RecommendationOut
from app.services import company_service, dashboard_service, engagement_service

router = APIRouter(tags=["company"])


@router.get("/api/company/profile", response_model=CompanyOut)
def profile(company: OwnCompany) -> CompanyOut:
    return company_service.to_out(company)


@router.put("/api/company/profile", response_model=CompanyOut)
def update_profile(body: CompanyDetailsUpdate, user: CompanyUser, company: OwnCompany, db: DbDep) -> CompanyOut:
    return company_service.update_details(db, company, user, body)


@router.post("/api/company/projects", response_model=CompanyOut, status_code=201)
def add_project(body: CompanyProjectIn, user: CompanyUser, company: OwnCompany, db: DbDep) -> CompanyOut:
    return company_service.add_project(db, company, user, body)


@router.delete("/api/company/projects/{item_id}", response_model=CompanyOut)
def remove_project(item_id: int, user: CompanyUser, company: OwnCompany, db: DbDep) -> CompanyOut:
    return company_service.remove_child(db, company, user, "project", item_id)


@router.post("/api/company/financials", response_model=CompanyOut, status_code=201)
def add_financial(body: CompanyFinancialIn, user: CompanyUser, company: OwnCompany, db: DbDep) -> CompanyOut:
    return company_service.add_financial(db, company, user, body)


@router.delete("/api/company/financials/{item_id}", response_model=CompanyOut)
def remove_financial(item_id: int, user: CompanyUser, company: OwnCompany, db: DbDep) -> CompanyOut:
    return company_service.remove_child(db, company, user, "financial", item_id)


@router.post("/api/company/credentials", response_model=CompanyOut, status_code=201)
def add_credential(body: CompanyCredentialIn, user: CompanyUser, company: OwnCompany, db: DbDep) -> CompanyOut:
    return company_service.add_credential(db, company, user, body)


@router.delete("/api/company/credentials/{item_id}", response_model=CompanyOut)
def remove_credential(item_id: int, user: CompanyUser, company: OwnCompany, db: DbDep) -> CompanyOut:
    return company_service.remove_child(db, company, user, "credential", item_id)


@router.get("/api/company/files", response_model=list[CompanyFileOut])
def list_files(company: OwnCompany, db: DbDep) -> list[CompanyFileOut]:
    return company_service.list_documents(db, company)


@router.post("/api/company/files", response_model=CompanyFileOut, status_code=201)
def upload_file(
    user: CompanyUser,
    company: OwnCompany,
    db: DbDep,
    storage: StorageDep,
    settings: SettingsDep,
    file: Annotated[UploadFile, File()],
    file_purpose: Annotated[str, Form()],
) -> CompanyFileOut:
    """Upload a supporting document (PDF/JPG/PNG). Uploads are recorded as 'uploaded', never as independently verified."""
    return company_service.upload_document(db, company, user, file.file, file.filename, file_purpose, storage, settings)


@router.get("/api/company/files/{doc_id}/download")
def download_file(doc_id: int, company: OwnCompany, db: DbDep, storage: StorageDep) -> FileResponse:
    doc = company_service.get_document(db, company, doc_id)
    return FileResponse(storage.path_for(doc.storage_key), media_type=doc.content_type, filename=doc.original_filename, headers={"Cache-Control": "private, no-store"})


@router.delete("/api/company/files/{doc_id}", status_code=204)
def delete_file(doc_id: int, user: CompanyUser, company: OwnCompany, db: DbDep, storage: StorageDep) -> Response:
    company_service.delete_document(db, company, user, doc_id, storage)
    return Response(status_code=204)


@router.get("/api/dashboard/company", response_model=CompanyDashboardOut)
def company_dashboard(company: OwnCompany, db: DbDep) -> CompanyDashboardOut:
    return dashboard_service.company_dashboard(db, company)


@router.get("/api/recommendations", response_model=list[RecommendationOut])
def recommendations(company: OwnCompany, db: DbDep, limit: int = 5) -> list[RecommendationOut]:
    """Open tenders in the company's domains, ranked with reasons (not a prediction of winning)."""
    return engagement_service.recommendations(db, company, limit=max(1, min(limit, 20)))


@router.post("/api/dashboard/company/new-tenders/seen", status_code=204)
def mark_new_tenders_seen(company: OwnCompany, db: DbDep) -> Response:
    engagement_service.mark_new_tenders_seen(db, company)
    return Response(status_code=204)


@router.get("/api/company/notifications", response_model=NotificationSettings)
def get_notifications(company: OwnCompany) -> NotificationSettings:
    return NotificationSettings(email_notifications=company.email_notifications)


@router.put("/api/company/notifications", response_model=NotificationSettings)
def put_notifications(body: NotificationSettings, company: OwnCompany, db: DbDep) -> NotificationSettings:
    return NotificationSettings(email_notifications=engagement_service.set_email_notifications(db, company, body.email_notifications))

