from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from app.api.deps import CurrentUser, DbDep
from app.domain.constants import UserRole
from app.models import CompanyDomain
from app.schemas.award import AwardOut, AwardOverviewOut, CompanyAwardProfileOut, MarketInsightsOut, TenderAwardInsightsOut, WinnerCount
from app.schemas.common import Paginated
from app.services import award_service, tender_service

router = APIRouter(prefix="/api/awards", tags=["awards"])


@router.get("/tenders/{tender_id}", response_model=TenderAwardInsightsOut)
def tender_insights(tender_id: str, _user: CurrentUser, db: DbDep) -> TenderAwardInsightsOut:
    """Who won this tender (if it is in the award list) and who won similar past contracts."""
    tender = tender_service.get_tender(db, tender_id)
    return award_service.tender_insights(db, tender)


@router.get("/market", response_model=MarketInsightsOut)
def market(user: CurrentUser, db: DbDep, domain: Annotated[list[str] | None, Query()] = None) -> MarketInsightsOut:
    """Market summary per domain. Without ``domain``: a company user's business domains, else every domain with awards."""
    domains = [d for d in (domain or []) if d.strip()]
    if not domains and user.role == UserRole.COMPANY_USER.value and user.company_id is not None:
        domains = list(db.scalars(select(CompanyDomain.domain).where(CompanyDomain.company_id == user.company_id).order_by(CompanyDomain.domain)).all())
    return award_service.market_insights(db, domains or None)


@router.get("/companies", response_model=CompanyAwardProfileOut)
def company(_user: CurrentUser, db: DbDep, key: Annotated[str, Query(min_length=1, max_length=255)]) -> CompanyAwardProfileOut:
    """A winning company's awards: contracts, values, domains, procuring entities and the contract list."""
    return award_service.company_profile(db, key)


@router.get("/overview", response_model=AwardOverviewOut)
def overview(_user: CurrentUser, db: DbDep, domain: Annotated[str | None, Query(max_length=64)] = None) -> AwardOverviewOut:
    """Market Insights page: totals, value bands, methods, domains, top winners, ministries and districts."""
    return award_service.overview(db, domain.strip() if domain and domain.strip() else None)


@router.get("/list", response_model=Paginated[AwardOut])
def list_awards(
    _user: CurrentUser,
    db: DbDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    domain: Annotated[str | None, Query(max_length=64)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100)] = 20,
) -> Paginated[AwardOut]:
    """Contract awards, most recent first; ``q`` searches title, company and procuring entity."""
    total, items = award_service.list_awards(db, q, domain or None, page, page_size)
    return Paginated[AwardOut](items=items, total=total, page=page, page_size=page_size)


@router.get("/winners", response_model=list[WinnerCount])
def winners(
    _user: CurrentUser,
    db: DbDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    domain: Annotated[str | None, Query(max_length=64)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[WinnerCount]:
    """Winning companies ranked by contracts won; ``q`` filters by company name."""
    return award_service.list_winners(db, q, domain or None, limit)
