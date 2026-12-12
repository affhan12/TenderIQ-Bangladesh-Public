"""Tender queries, serialisation and domain rules."""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import Literal

from sqlalchemy import Select, and_, case, exists, false, func, not_, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.domain.constants import DOMAINS, DomainSource
from app.domain.dates import DHAKA, utcnow
from app.models import Tender, TenderDomain, TenderSourceRecord
from app.schemas.common import Paginated
from app.schemas.tender import TenderBrief, TenderDetailOut, TenderDomainOut, TenderFacets, TenderOut, TenderSourceRecordOut

TenderSort = Literal["closing_soon", "closing_asc", "closing_desc", "published_desc", "published_asc", "title_asc"]
MAX_PAGE_SIZE = 200


def effective_domains(tender: Tender) -> list[str]:
    """Domains used for filtering and matching: administrator corrections if any, else collection labels,
    else keyword-rule labels (tenders from the daily scraper). Model suggestions never count."""
    for source in (DomainSource.ADMIN, DomainSource.PORTAL, DomainSource.RULE):
        found = [d.domain for d in tender.domains if d.source == source]
        if found:
            return found
    return []


def tender_status(tender: Tender, now: datetime | None = None) -> str:
    return "open" if tender.closing_at > (now or utcnow()) else "closed"


def _domains_out(tender: Tender) -> list[TenderDomainOut]:
    """Admin labels first (they win), then collection, then keyword-rule labels, then model suggestions (highest margin first)."""
    order = {DomainSource.ADMIN.value: 0, DomainSource.PORTAL.value: 1, DomainSource.RULE.value: 2, DomainSource.MODEL.value: 3}
    rows = sorted(tender.domains, key=lambda d: (order.get(d.source, 9), -(d.score or 0.0), d.id))
    return [TenderDomainOut(domain=d.domain, source=d.source, score=d.score) for d in rows]


def to_out(tender: Tender, variant_count: int = 1) -> TenderOut:
    return TenderOut(
        id=tender.id,
        egp_tender_id=tender.egp_tender_id,
        title=tender.canonical_title,
        organization=tender.organization,
        procurement_method=tender.procurement_method,
        tender_type=tender.tender_type,
        portal_category=tender.portal_category,
        published_at=tender.published_at,
        closing_at=tender.closing_at,
        status=tender_status(tender),
        requirement_set_status=tender.requirement_set_status,
        domains=_domains_out(tender),
        source_url=tender.source_url,
        portal_status=tender.portal_status,
        title_variant_count=variant_count,
    )


def to_brief(tender: Tender) -> TenderBrief:
    return TenderBrief(
        id=tender.id,
        egp_tender_id=tender.egp_tender_id,
        title=tender.canonical_title,
        organization=tender.organization,
        closing_at=tender.closing_at,
        status=tender_status(tender),
        domains=_domains_out(tender),
    )


def get_tender(db: Session, tender_id: int | str) -> Tender:
    try:
        tid = int(tender_id)
    except (TypeError, ValueError) as exc:
        raise NotFoundError("Tender not found.") from exc
    tender = db.get(Tender, tid)
    if tender is None:
        raise NotFoundError("Tender not found.")
    return tender


def get_detail(db: Session, tender_id: int | str) -> TenderDetailOut:
    tender = get_tender(db, tender_id)
    records = list(db.scalars(select(TenderSourceRecord).where(TenderSourceRecord.tender_id == tender.id).order_by(TenderSourceRecord.id)))
    variants: list[str] = []
    for r in records:
        if r.title not in variants:
            variants.append(r.title)
    base = to_out(tender, max(1, len(variants)))
    return TenderDetailOut(
        **base.model_dump(),
        title_variants=variants,
        source_records=[TenderSourceRecordOut(row_number=r.row_number, title=r.title, portal_category=r.portal_category, import_batch_id=r.import_batch_id, created_at=r.created_at) for r in records],
    )


def domain_filter(domain: str):
    """SQL condition: tender's effective domains include ``domain`` (same precedence as ``effective_domains``)."""

    def has(source: DomainSource):
        return exists().where(TenderDomain.tender_id == Tender.id, TenderDomain.source == source.value)

    def match(source: DomainSource):
        return exists().where(TenderDomain.tender_id == Tender.id, TenderDomain.source == source.value, TenderDomain.domain == domain)

    return or_(
        match(DomainSource.ADMIN),
        and_(not_(has(DomainSource.ADMIN)), match(DomainSource.PORTAL)),
        and_(not_(has(DomainSource.ADMIN)), not_(has(DomainSource.PORTAL)), match(DomainSource.RULE)),
    )


def any_domain_filter(domains: list[str]):
    return or_(*(domain_filter(d) for d in domains)) if domains else false()


def dhaka_day_bounds(d: date) -> tuple[datetime, datetime]:
    """UTC [start, end) for a calendar day in Asia/Dhaka."""
    start = datetime.combine(d, time.min, DHAKA).astimezone(UTC).replace(tzinfo=None)
    return start, start + timedelta(days=1)


def _escape_like(text: str) -> str:
    return text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def build_query(
    *,
    q: str | None = None,
    domain: str | None = None,
    procurement_method: str | None = None,
    organization: str | None = None,
    status: str | None = None,
    closing_from: date | None = None,
    closing_to: date | None = None,
    published_from: date | None = None,
    published_to: date | None = None,
    requirement_set_status: str | None = None,
) -> Select[tuple[Tender]]:
    stmt = select(Tender)
    now = utcnow()
    if q and q.strip():
        term = f"%{_escape_like(q.strip())}%"
        stmt = stmt.where(or_(Tender.canonical_title.ilike(term, escape="\\"), Tender.organization.ilike(term, escape="\\"), Tender.egp_tender_id.like(term, escape="\\")))
    if domain:
        stmt = stmt.where(domain_filter(domain))
    if procurement_method:
        stmt = stmt.where(Tender.procurement_method == procurement_method)
    if organization:
        stmt = stmt.where(Tender.organization == organization)
    if status == "open":
        stmt = stmt.where(Tender.closing_at > now)
    elif status == "closed":
        stmt = stmt.where(Tender.closing_at <= now)
    if closing_from:
        stmt = stmt.where(Tender.closing_at >= dhaka_day_bounds(closing_from)[0])
    if closing_to:
        stmt = stmt.where(Tender.closing_at < dhaka_day_bounds(closing_to)[1])
    if published_from:
        stmt = stmt.where(Tender.published_at >= dhaka_day_bounds(published_from)[0])
    if published_to:
        stmt = stmt.where(Tender.published_at < dhaka_day_bounds(published_to)[1])
    if requirement_set_status:
        stmt = stmt.where(Tender.requirement_set_status == requirement_set_status)
    return stmt


_ORDER = {
    "closing_asc": (Tender.closing_at.asc(), Tender.id.asc()),
    "closing_desc": (Tender.closing_at.desc(), Tender.id.desc()),
    "published_desc": (Tender.published_at.desc(), Tender.id.desc()),
    "published_asc": (Tender.published_at.asc(), Tender.id.asc()),
    "title_asc": (Tender.canonical_title.asc(), Tender.id.asc()),
}


def _closing_soon_order(now: datetime) -> tuple:  # type: ignore[type-arg]
    """Open tenders first, the one closing soonest on top; then closed tenders, most recently closed first."""
    is_open = Tender.closing_at > now
    return (case((is_open, 0), else_=1), case((is_open, Tender.closing_at), else_=None).asc(), Tender.closing_at.desc(), Tender.id.asc())


def list_tenders(db: Session, *, sort: TenderSort = "closing_asc", page: int = 1, page_size: int = 12, **filters: object) -> Paginated[TenderOut]:
    page = max(1, page)
    page_size = max(1, min(MAX_PAGE_SIZE, page_size))
    stmt = build_query(**filters)  # type: ignore[arg-type]
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    order = _closing_soon_order(utcnow()) if sort == "closing_soon" else _ORDER.get(sort, _ORDER["closing_asc"])
    rows = db.scalars(stmt.order_by(*order).offset((page - 1) * page_size).limit(page_size)).all()
    counts = variant_counts(db, [t.id for t in rows])
    return Paginated[TenderOut](items=[to_out(t, counts.get(t.id, 1)) for t in rows], total=total, page=page, page_size=page_size)


def variant_counts(db: Session, tender_ids: list[int]) -> dict[int, int]:
    if not tender_ids:
        return {}
    stmt = select(TenderSourceRecord.tender_id, func.count(func.distinct(TenderSourceRecord.title))).where(TenderSourceRecord.tender_id.in_(tender_ids)).group_by(TenderSourceRecord.tender_id)
    return {tid: max(1, n) for tid, n in db.execute(stmt)}


def facets(db: Session) -> TenderFacets:
    methods = [m for m in db.scalars(select(Tender.procurement_method).distinct().order_by(Tender.procurement_method)) if m]
    orgs = [o for o in db.scalars(select(Tender.organization).distinct().order_by(Tender.organization)) if o]
    return TenderFacets(procurement_methods=methods, organizations=orgs, domains=list(DOMAINS))
