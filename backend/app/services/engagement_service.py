"""Recommendations, new-tender alerts and the company's e-mail setting."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.constants import RequirementSetStatus, TrackingStatus
from app.domain.dates import utcnow
from app.models import Company, Tender, TrackedTender
from app.schemas.engagement import NewTendersOut, RecommendationOut

from .match_service import latest_results
from .tender_service import any_domain_filter, effective_domains, to_brief, to_out, variant_counts

#: Tenders closing sooner than this are not recommended (too little time to prepare).
MIN_HOURS_TO_PREPARE = 6
#: First visit: "new" means added in the last week.
NEW_WINDOW = timedelta(days=7)
_DONE = {TrackingStatus.SUBMITTED.value, TrackingStatus.WON.value, TrackingStatus.LOST.value}


def recommendations(db: Session, company: Company, now: datetime | None = None, limit: int = 5) -> list[RecommendationOut]:
    """Open tenders in the company's domains, ranked by eligibility result, readiness and time left.

    A transparent points scheme, not a prediction: every point comes with a reason shown to the user.
    """
    now = now or utcnow()
    domains = [d.domain for d in company.domains]
    if not domains:
        return []
    candidates = list(
        db.scalars(
            select(Tender).where(Tender.closing_at > now + timedelta(hours=MIN_HOURS_TO_PREPARE), any_domain_filter(domains)).order_by(Tender.closing_at.asc()).limit(400)
        )
    )
    labels = {int(r.tender_id): r.label for r in latest_results(db, company)}
    tracked = dict(db.execute(select(TrackedTender.tender_id, TrackedTender.status).where(TrackedTender.company_id == company.id)).tuples().all())
    scored: list[tuple[int, datetime, Tender, list[str]]] = []
    for t in candidates:
        if tracked.get(t.id) in _DONE:
            continue
        shared = [d for d in effective_domains(t) if d in domains]
        score, reasons = 30, [f"In your domain: {', '.join(shared)}"]
        label = labels.get(t.id)
        if label == "relevant":
            score, reasons = score + 40, [*reasons, "Your eligibility check passed (preliminary)"]
        elif label == "possibly_relevant":
            score, reasons = score + 20, [*reasons, "Eligibility check: possibly relevant"]
        elif label == "not_eligible":
            score, reasons = score - 40, [*reasons, "Eligibility check failed a mandatory requirement"]
        elif t.requirement_set_status == RequirementSetStatus.COMPLETE.value:
            score, reasons = score + 15, [*reasons, "Requirements reviewed: you can check eligibility now"]
        days = (t.closing_at - now).total_seconds() / 86400
        if days >= 7:
            score, reasons = score + 10, [*reasons, f"{int(days)} days to prepare"]
        elif days >= 3:
            score, reasons = score + 5, [*reasons, f"{int(days)} days to prepare"]
        else:
            score, reasons = score - 10, [*reasons, "Closes in under 3 days"]
        if tracked.get(t.id):
            score, reasons = score + 5, [*reasons, "You saved this tender"]
        scored.append((score, t.closing_at, t, reasons))
    scored.sort(key=lambda x: (-x[0], x[1]))
    top = scored[:limit]
    counts = variant_counts(db, [t.id for _, _, t, _ in top])
    return [RecommendationOut(tender=to_out(t, counts.get(t.id, 1)), score=s, reasons=r) for s, _, t, r in top]


def db_now(db: Session) -> datetime:
    """The database's clock. ``created_at`` columns are filled by the database (``now()``), so "new since"
    comparisons use the same clock even if MySQL runs in local time instead of UTC."""
    return db.scalar(select(func.now()))  # type: ignore[return-value]


def new_tenders(db: Session, company: Company, now: datetime | None = None, limit: int = 5) -> NewTendersOut | None:
    """Open tenders in the company's domains added since the company last marked them as seen."""
    now = now or utcnow()
    domains = [d.domain for d in company.domains]
    if not domains:
        return None
    since = company.new_tenders_seen_at or max(company.created_at, db_now(db) - NEW_WINDOW)
    base = select(Tender).where(Tender.created_at > since, Tender.closing_at > now, any_domain_filter(domains))
    count = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    items = db.scalars(base.order_by(Tender.created_at.desc(), Tender.id.desc()).limit(limit)).all()
    return NewTendersOut(count=count, since=since, items=[to_brief(t) for t in items])


def mark_new_tenders_seen(db: Session, company: Company) -> None:
    company.new_tenders_seen_at = db_now(db)
    db.commit()


def set_email_notifications(db: Session, company: Company, enabled: bool) -> bool:
    company.email_notifications = enabled
    db.commit()
    return company.email_notifications
