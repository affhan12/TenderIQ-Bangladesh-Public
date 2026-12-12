from __future__ import annotations

from fastapi import APIRouter, Response

from app.api.deps import CompanyUser, DbDep, OwnCompany, VerifiedCompany
from app.schemas.tracking import BidChecklistOut, BidChecklistUpdate, TrackedTenderOut, TrackingUpdate, TrackRequest
from app.services import tracking_service

router = APIRouter(prefix="/api/tracked-tenders", tags=["tracking"])


@router.get("", response_model=list[TrackedTenderOut])
def list_tracked(company: OwnCompany, db: DbDep) -> list[TrackedTenderOut]:
    return tracking_service.list_tracked(db, company)


@router.post("", response_model=TrackedTenderOut, status_code=201)
def save(body: TrackRequest, user: CompanyUser, company: VerifiedCompany, db: DbDep) -> TrackedTenderOut:
    """Save a tender (status 'saved'). Saving an already-tracked tender returns the existing entry."""
    return tracking_service.save(db, company, user, body.tender_id)


@router.patch("/{item_id}", response_model=TrackedTenderOut)
def update(item_id: int, body: TrackingUpdate, user: CompanyUser, company: VerifiedCompany, db: DbDep) -> TrackedTenderOut:
    return tracking_service.update_status(db, company, user, item_id, body.status)


@router.delete("/{item_id}", status_code=204)
def remove(item_id: int, company: OwnCompany, db: DbDep) -> Response:
    tracking_service.remove(db, company, item_id)
    return Response(status_code=204)


checklist_router = APIRouter(prefix="/api/tenders", tags=["tracking"])


@checklist_router.get("/{tender_id}/bid-checklist", response_model=BidChecklistOut)
def get_checklist(tender_id: str, company: OwnCompany, db: DbDep) -> BidChecklistOut:
    """Bid preparation checklist for this company and tender (TenderIQ does not submit bids)."""
    return tracking_service.bid_checklist(db, company, tender_id)


@checklist_router.put("/{tender_id}/bid-checklist", response_model=BidChecklistOut)
def put_checklist(tender_id: str, body: BidChecklistUpdate, user: CompanyUser, company: VerifiedCompany, db: DbDep) -> BidChecklistOut:
    return tracking_service.update_checklist(db, company, user, tender_id, body.done)
