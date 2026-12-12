from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbDep
from app.core.errors import ValidationAppError
from app.domain.constants import DOMAINS
from app.schemas.common import Paginated
from app.schemas.tender import TenderDetailOut, TenderFacets, TenderOut
from app.services import tender_service

router = APIRouter(prefix="/api/tenders", tags=["tenders"])

SortParam = Literal["closing_soon", "closing_asc", "closing_desc", "published_desc", "published_asc", "title_asc"]


def _blank(v: str | None) -> str | None:
    return v.strip() if v and v.strip() else None


def _date(v: str | None, name: str) -> date | None:
    v = _blank(v)
    if v is None:
        return None
    try:
        return date.fromisoformat(v)
    except ValueError as exc:
        raise ValidationAppError(f"{name} must be a date in YYYY-MM-DD format.") from exc


@router.get("", response_model=Paginated[TenderOut])
def list_tenders(
    _user: CurrentUser,
    db: DbDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    domain: str | None = None,
    procurement_method: Annotated[str | None, Query(alias="procurementMethod")] = None,
    organization: str | None = None,
    status: str | None = None,
    closing_from: Annotated[str | None, Query(alias="closingFrom")] = None,
    closing_to: Annotated[str | None, Query(alias="closingTo")] = None,
    published_from: Annotated[str | None, Query(alias="publishedFrom")] = None,
    published_to: Annotated[str | None, Query(alias="publishedTo")] = None,
    sort: SortParam = "closing_asc",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=tender_service.MAX_PAGE_SIZE)] = 12,
) -> Paginated[TenderOut]:
    domain = _blank(domain)
    if domain and domain not in DOMAINS:
        raise ValidationAppError("Unknown domain.")
    status = _blank(status)
    if status and status not in ("open", "closed"):
        raise ValidationAppError("status must be 'open' or 'closed'.")
    return tender_service.list_tenders(
        db,
        sort=sort,
        page=page,
        page_size=page_size,
        q=_blank(q),
        domain=domain,
        procurement_method=_blank(procurement_method),
        organization=_blank(organization),
        status=status,
        closing_from=_date(closing_from, "closingFrom"),
        closing_to=_date(closing_to, "closingTo"),
        published_from=_date(published_from, "publishedFrom"),
        published_to=_date(published_to, "publishedTo"),
    )


@router.get("/facets", response_model=TenderFacets)
def facets(_user: CurrentUser, db: DbDep) -> TenderFacets:
    return tender_service.facets(db)


@router.get("/{tender_id}", response_model=TenderDetailOut)
def get_tender(tender_id: str, _user: CurrentUser, db: DbDep) -> TenderDetailOut:
    return tender_service.get_detail(db, tender_id)
