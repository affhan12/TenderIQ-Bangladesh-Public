"""Company and admin dashboards, tender statistics and activity timelines."""

from __future__ import annotations

from datetime import UTC, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.constants import DOMAINS, MATCHING_DOMAINS, DomainSource, RequirementSetStatus, TrackingStatus, UserRole
from app.domain.dates import DHAKA, utcnow
from app.models import Company, Tender, TenderDomain, TrackedTender, User
from app.schemas.admin import (
    AdminDashboardOut,
    CompanyDashboardOut,
    DomainCount,
    DayCount,
    DomainOpenClosed,
    MatchingScope,
    MethodCount,
    NamedCount,
    StatisticsTotals,
    TenderStatisticsOut,
    WeekCount,
)
from app.schemas.common import ActivityOut

from . import activity, engagement_service
from .company_service import profile_gaps
from .match_service import latest_results
from .tender_service import any_domain_filter, domain_filter, to_out, variant_counts
from .tracking_service import deadline_alerts


def _activities(rows) -> list[ActivityOut]:
    return [ActivityOut(id=a.id, kind=a.kind, message=a.message, at=a.created_at) for a in rows]


def company_dashboard(db: Session, company: Company) -> CompanyDashboardOut:
    now = utcnow()
    domains = [d.domain for d in company.domains]
    open_in_domains = select(Tender).where(Tender.closing_at > now, any_domain_filter(domains)) if domains else None
    relevant = db.scalar(select(func.count()).select_from(open_in_domains.subquery())) if open_in_domains is not None else 0
    recent = db.scalars(open_in_domains.order_by(Tender.published_at.desc()).limit(6)).all() if open_in_domains is not None else []
    results = latest_results(db, company)
    overview = {"relevant": 0, "possibly_relevant": 0, "not_eligible": 0}
    for r in results:
        overview[r.label] = overview.get(r.label, 0) + 1
    tracked = db.execute(select(TrackedTender.status, func.count()).where(TrackedTender.company_id == company.id).group_by(TrackedTender.status)).tuples().all()
    by_status = dict(tracked)
    gaps = profile_gaps(company)
    counts = variant_counts(db, [t.id for t in recent])
    weeks: list[WeekCount] = []
    open_by_domain: list[DomainCount] = []
    if open_in_domains is not None:
        closing = db.scalars(select(Tender.closing_at).where(Tender.closing_at > now, any_domain_filter(domains))).all()
        weeks = _weeks(closing, limit=8)
        open_by_domain = sorted(
            (DomainCount(domain=d, count=db.scalar(select(func.count(Tender.id)).where(Tender.closing_at > now, domain_filter(d))) or 0) for d in domains),
            key=lambda x: -x.count,
        )
    return CompanyDashboardOut(
        relevant_open_tenders=relevant or 0,
        matched_tenders=overview["relevant"] + overview["possibly_relevant"],
        saved_tenders=by_status.get(TrackingStatus.SAVED.value, 0),
        tracked_applications=sum(n for s, n in by_status.items() if s != TrackingStatus.SAVED.value),
        match_overview=overview,
        recent_opportunities=[to_out(t, counts.get(t.id, 1)) for t in recent],
        recent_activities=_activities(activity.recent(db, "company", company.id)),
        profile_completion={"percent": round((8 - len(gaps)) / 8 * 100), "missing": gaps},
        deadline_alerts=deadline_alerts(db, company, now),
        recommendations=engagement_service.recommendations(db, company, now),
        new_tenders=engagement_service.new_tenders(db, company, now),
        closing_by_week=weeks,
        tracking_by_status=[NamedCount(name=s.value, count=int(by_status.get(s.value, 0))) for s in TrackingStatus],
        open_by_domain=open_by_domain,
    )


def admin_dashboard(db: Session) -> AdminDashboardOut:
    now = utcnow()
    total = db.scalar(select(func.count(Tender.id))) or 0
    open_n = db.scalar(select(func.count(Tender.id)).where(Tender.closing_at > now)) or 0
    users = db.execute(select(User.is_active, func.count()).where(User.role == UserRole.COMPANY_USER.value).group_by(User.is_active)).tuples().all()
    user_counts = {bool(k): v for k, v in users}
    pending = db.scalar(select(func.count(Tender.id)).where(Tender.requirement_set_status == RequirementSetStatus.PENDING_REVIEW.value)) or 0
    by_domain = [DomainCount(domain=d, count=db.scalar(select(func.count(Tender.id)).where(domain_filter(d))) or 0) for d in DOMAINS]
    req = dict(db.execute(select(Tender.requirement_set_status, func.count()).group_by(Tender.requirement_set_status)).tuples().all())
    return AdminDashboardOut(
        total_tenders=total,
        open_tenders=open_n,
        closed_tenders=total - open_n,
        total_company_users=sum(user_counts.values()),
        active_company_users=user_counts.get(True, 0),
        pending_requirement_reviews=pending,
        by_domain=by_domain,
        recent_activities=_activities(activity.recent(db, "admin")),
        published_by_day=_published_by_day(db, now),
        by_requirement_status={s.value: int(req.get(s.value, 0)) for s in RequirementSetStatus},
        company_verification=_company_verification(db),
    )


def statistics(db: Session) -> TenderStatisticsOut:
    now = utcnow()
    by_domain = []
    for d in DOMAINS:
        open_n = db.scalar(select(func.count(Tender.id)).where(domain_filter(d), Tender.closing_at > now)) or 0
        closed_n = db.scalar(select(func.count(Tender.id)).where(domain_filter(d), Tender.closing_at <= now)) or 0
        by_domain.append(DomainOpenClosed(domain=d, open=open_n, closed=closed_n))
    req = dict(db.execute(select(Tender.requirement_set_status, func.count()).group_by(Tender.requirement_set_status)).tuples().all())
    methods = db.execute(select(Tender.procurement_method, func.count()).group_by(Tender.procurement_method).order_by(func.count().desc())).tuples().all()
    in_scope = select(Tender.id).where(Tender.closing_at > now, any_domain_filter(sorted(MATCHING_DOMAINS)))
    in_scope_n = db.scalar(select(func.count()).select_from(in_scope.subquery())) or 0
    reviewed_n = db.scalar(select(func.count()).select_from(in_scope.where(Tender.requirement_set_status == RequirementSetStatus.COMPLETE.value).subquery())) or 0
    return TenderStatisticsOut(
        by_domain=by_domain,
        by_requirement_status={s.value: int(req.get(s.value, 0)) for s in RequirementSetStatus},
        by_procurement_method=[MethodCount(method=m, count=n) for m, n in methods],
        closing_by_week=_weeks(db.scalars(select(Tender.closing_at).where(Tender.closing_at > now)).all()),
        matching_scope=MatchingScope(in_scope_open=in_scope_n, with_reviewed_requirements=reviewed_n),
        **_extra_statistics(db, now),
    )


def _weeks(closing_times, limit: int | None = None) -> list[WeekCount]:  # type: ignore[no-untyped-def]
    """Count closing times per Dhaka week (starting Monday), soonest week first."""
    weeks: dict[str, int] = {}
    for closing in closing_times:
        local = closing.replace(tzinfo=UTC).astimezone(DHAKA).date()
        monday = (local - timedelta(days=local.weekday())).isoformat()
        weeks[monday] = weeks.get(monday, 0) + 1
    rows = [WeekCount(week_start=k, count=v) for k, v in sorted(weeks.items())]
    return rows[:limit] if limit else rows


def _published_by_day(db: Session, now) -> list[DayCount]:  # type: ignore[no-untyped-def]
    """Tenders published per Dhaka day over the last 30 days (zero days included)."""
    today = now.replace(tzinfo=UTC).astimezone(DHAKA).date()
    first_day = today - timedelta(days=29)
    days = {(first_day + timedelta(days=i)).isoformat(): 0 for i in range(30)}
    for (published,) in db.execute(select(Tender.published_at).where(Tender.published_at >= now - timedelta(days=31))):
        key = published.replace(tzinfo=UTC).astimezone(DHAKA).date().isoformat()
        if key in days:
            days[key] += 1
    return [DayCount(day=k, count=v) for k, v in days.items()]


def _company_verification(db: Session) -> list[NamedCount]:
    """Companies by document verification state."""
    from app.services import verification_service

    names = {"verified": "Verified", "pending": "Awaiting review", "rejected": "Rejected", "unverified": "Documents missing"}
    counts = dict.fromkeys(names.values(), 0)
    for company in db.scalars(select(Company)).all():
        counts[names[verification_service.status_of(company).status]] += 1
    return [NamedCount(name=k, count=v) for k, v in counts.items()]


def _extra_statistics(db: Session, now) -> dict:  # type: ignore[no-untyped-def]
    """Totals, daily publications, label sources, top organizations, tender types and e-GP statuses."""
    count = lambda *where: db.scalar(select(func.count(Tender.id)).where(*where)) or 0  # noqa: E731
    total = count()
    open_n = count(Tender.closing_at > now)
    scraped = count(Tender.portal_status.is_not(None))

    # Label source per tender, by the priority used for filtering: admin > collection label > keyword rule.
    ids: dict[str, set[int]] = {}
    for source in (DomainSource.ADMIN, DomainSource.PORTAL, DomainSource.RULE):
        ids[source.value] = set(db.scalars(select(TenderDomain.tender_id).where(TenderDomain.source == source.value).distinct()))
    admin = ids["admin"]
    portal = ids["portal"] - admin
    rule = ids["rule"] - admin - ids["portal"]
    labelled = len(admin) + len(portal) + len(rule)


    orgs = db.execute(
        select(Tender.organization, func.count()).where(Tender.closing_at > now).group_by(Tender.organization).order_by(func.count().desc()).limit(10)
    ).tuples().all()
    types = db.execute(select(Tender.tender_type, func.count()).group_by(Tender.tender_type).order_by(func.count().desc())).tuples().all()
    statuses = db.execute(
        select(Tender.portal_status, func.count()).where(Tender.portal_status.is_not(None)).group_by(Tender.portal_status).order_by(func.count().desc())
    ).tuples().all()

    return {
        "totals": StatisticsTotals(
            total=total,
            open=open_n,
            closed=total - open_n,
            published_last_7_days=count(Tender.published_at >= now - timedelta(days=7)),
            closing_next_7_days=count(Tender.closing_at > now, Tender.closing_at <= now + timedelta(days=7)),
            unclassified=total - labelled,
            scraped=scraped,
            imported=total - scraped,
        ),
        "published_by_day": _published_by_day(db, now),
        "label_sources": [
            NamedCount(name="Set by admin", count=len(admin)),
            NamedCount(name="e-GP collection label", count=len(portal)),
            NamedCount(name="Keyword rule", count=len(rule)),
            NamedCount(name="Unclassified", count=total - labelled),
        ],
        "top_organizations": [NamedCount(name=o, count=n) for o, n in orgs],
        "by_tender_type": [NamedCount(name=t or "Not stated", count=n) for t, n in types],
        "by_portal_status": [NamedCount(name=s, count=n) for s, n in statuses],
    }


def admin_activities(db: Session, limit: int = 50) -> list[ActivityOut]:
    return _activities(activity.recent(db, "admin", limit=limit))
