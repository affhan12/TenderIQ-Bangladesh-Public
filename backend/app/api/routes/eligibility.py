from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, File, UploadFile

from app.api.deps import CompanyUser, DbDep, OwnCompany, SettingsDep, StorageDep, VerifiedCompany
from app.schemas.admin import TenderDocumentOut
from app.schemas.match import EligibilityAvailability, MatchResultOut, SelfReviewIn, SelfReviewOut
from app.services import match_service, self_review_service
from app.services.tender_service import get_tender

router = APIRouter(tags=["eligibility"])


@router.get("/api/tenders/{tender_id}/eligibility/availability", response_model=EligibilityAvailability)
def availability(tender_id: str, _user: CompanyUser, company: OwnCompany, db: DbDep, settings: SettingsDep) -> EligibilityAvailability:
    from app.services.verification_service import is_verified

    return match_service.availability(db, get_tender(db, tender_id), company, verified=is_verified(company, settings))


@router.post("/api/tenders/{tender_id}/eligibility", response_model=MatchResultOut)
def check(tender_id: str, user: CompanyUser, company: VerifiedCompany, db: DbDep) -> MatchResultOut:
    """Run rule-based preliminary matching against admin-reviewed requirements and store the result."""
    return match_service.check_eligibility(db, company, user, tender_id)


@router.get("/api/match-results", response_model=list[MatchResultOut])
def results(company: OwnCompany, db: DbDep, tenderId: str | None = None) -> list[MatchResultOut]:  # noqa: N803 - frontend param name
    tid = get_tender(db, tenderId).id if tenderId else None
    return match_service.latest_results(db, company, tid)


@router.get("/api/match-results/{tender_id}/history", response_model=list[MatchResultOut])
def history(tender_id: str, company: OwnCompany, db: DbDep) -> list[MatchResultOut]:
    return match_service.history(db, company, get_tender(db, tender_id).id)


# --------------------------------------------------------------------------- company self-review


@router.get("/api/tenders/{tender_id}/self-review", response_model=SelfReviewOut)
def get_self_review(tender_id: str, company: OwnCompany, db: DbDep) -> SelfReviewOut:
    """Extracted requirements with this company's own decisions (visible to this company only)."""
    return self_review_service.get_review(db, company, tender_id)


@router.put("/api/tenders/{tender_id}/self-review", response_model=SelfReviewOut)
def put_self_review(tender_id: str, body: SelfReviewIn, user: CompanyUser, company: VerifiedCompany, db: DbDep) -> SelfReviewOut:
    return self_review_service.save_review(db, company, user, tender_id, body)


@router.post("/api/tenders/{tender_id}/tender-pdf", response_model=TenderDocumentOut, status_code=201)
def company_upload_pdf(
    tender_id: str, user: CompanyUser, company: VerifiedCompany, db: DbDep, storage: StorageDep, settings: SettingsDep, file: Annotated[UploadFile, File()]
) -> TenderDocumentOut:
    """A company uploads the tender notice PDF; it also goes to the administrator's review queue."""
    return self_review_service.upload_pdf(db, company, user, tender_id, file.file, file.filename, storage, settings)


@router.post("/api/tenders/{tender_id}/review-request", response_model=SelfReviewOut)
def request_review(tender_id: str, user: CompanyUser, company: VerifiedCompany, db: DbDep) -> SelfReviewOut:
    """Ask the administrator to review this tender's requirements (for every company)."""
    return self_review_service.request_review(db, company, user, tender_id)

