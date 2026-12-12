"""Saved and tracked tenders. One record per company and tender; the status moves through
saved → preparing → submitted → won/lost and is always set by the company (no bids are submitted)."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationAppError
from app.domain.bid_checklist import CREDENTIAL_LABELS, DEADLINE_ALERT_HOURS, DEFAULT_CREDENTIALS, MANUAL_KEYS, MANUAL_STEPS
from app.domain.constants import CREDENTIAL_FOR_PURPOSE, CREDENTIAL_REQUIREMENTS, REVIEWED_STATUSES, CredentialType, RequirementType, TrackingStatus
from app.domain.dates import utcnow
from app.models import Company, Tender, TenderRequirement, TrackedTender, User
from app.schemas.tracking import BidChecklistOut, ChecklistItem, DeadlineAlert, TrackedTenderOut

from .activity import log_company, short
from .company_service import profile_gaps, uploaded_purposes
from .match_service import availability, latest_results
from .tender_service import get_tender, to_brief

STATUS_LABELS = {
    TrackingStatus.SAVED: "Saved",
    TrackingStatus.PREPARING: "Preparing bid",
    TrackingStatus.SUBMITTED: "Submitted (on e-GP)",
    TrackingStatus.WON: "Won",
    TrackingStatus.LOST: "Lost",
}


def _out(db: Session, item: TrackedTender) -> TrackedTenderOut:
    tender = get_tender(db, item.tender_id)
    return TrackedTenderOut(id=item.id, tender_id=item.tender_id, tender=to_brief(tender), status=item.status, updated_at=item.updated_at)


def list_tracked(db: Session, company: Company) -> list[TrackedTenderOut]:
    rows = db.scalars(select(TrackedTender).where(TrackedTender.company_id == company.id).order_by(TrackedTender.updated_at.desc(), TrackedTender.id.desc()))
    return [_out(db, r) for r in rows]


def save(db: Session, company: Company, actor: User, tender_id: str | int) -> TrackedTenderOut:
    tender = get_tender(db, tender_id)
    existing = db.scalar(select(TrackedTender).where(TrackedTender.company_id == company.id, TrackedTender.tender_id == tender.id))
    if existing:
        return _out(db, existing)
    item = TrackedTender(company_id=company.id, tender_id=tender.id, status=TrackingStatus.SAVED.value)
    db.add(item)
    log_company(db, company.id, actor.id, "tender_saved", f"Saved tender: {short(tender.canonical_title)}")
    try:
        db.commit()
    except IntegrityError:  # double click / concurrent save
        db.rollback()
        item = db.scalar(select(TrackedTender).where(TrackedTender.company_id == company.id, TrackedTender.tender_id == tender.id))
        assert item is not None
    db.refresh(item)
    return _out(db, item)


def _own(db: Session, company: Company, item_id: int) -> TrackedTender:
    item = db.get(TrackedTender, item_id)
    if item is None or item.company_id != company.id:
        raise NotFoundError("Tracked tender not found.")
    return item


def update_status(db: Session, company: Company, actor: User, item_id: int, status: TrackingStatus) -> TrackedTenderOut:
    item = _own(db, company, item_id)
    if item.status != status.value:
        item.status = status.value
        tender = get_tender(db, item.tender_id)
        log_company(db, company.id, actor.id, "tracking_updated", f'Status set to "{STATUS_LABELS[status]}" for {short(tender.canonical_title, 60)}')
        db.commit()
        db.refresh(item)
    return _out(db, item)


def remove(db: Session, company: Company, item_id: int) -> None:
    item = _own(db, company, item_id)
    db.delete(item)
    db.commit()


# --------------------------------------------------------------------------- bid preparation checklist

_PURPOSE_FOR_CREDENTIAL = {ctype: purpose.value for purpose, ctype in CREDENTIAL_FOR_PURPOSE.items()}
_LABEL_NAMES = {"relevant": "Relevant", "possibly_relevant": "Possibly relevant", "not_eligible": "Not eligible"}


def _hours_left(tender: Tender, now: datetime) -> int:
    return int((tender.closing_at - now).total_seconds() // 3600)


def _required_credentials(db: Session, tender: Tender) -> list[CredentialType]:
    reviewed = db.scalars(
        select(TenderRequirement.req_type).where(
            TenderRequirement.tender_id == tender.id,
            TenderRequirement.review_status.in_([s.value for s in REVIEWED_STATUSES]),
            TenderRequirement.req_type.in_([t.value for t in CREDENTIAL_REQUIREMENTS]),
        )
    ).all()
    found = [CredentialType(RequirementType(t).value) for t in dict.fromkeys(reviewed)]
    return found or list(DEFAULT_CREDENTIALS)


def bid_checklist(db: Session, company: Company, tender_id: int | str, now: datetime | None = None) -> BidChecklistOut:
    now = now or utcnow()
    tender = get_tender(db, tender_id)
    item = db.scalar(select(TrackedTender).where(TrackedTender.company_id == company.id, TrackedTender.tender_id == tender.id))
    ticked = set(item.checklist or []) if item else set()

    gaps = profile_gaps(company)
    items = [ChecklistItem(key="profile", label="Company profile complete", done=not gaps, auto=True, detail=("Missing: " + ", ".join(gaps)) if gaps else None, fix="profile")]

    purposes = uploaded_purposes(company)
    needed = _required_credentials(db, tender)
    missing = [CREDENTIAL_LABELS[c] for c in needed if _PURPOSE_FOR_CREDENTIAL.get(c) not in purposes]
    items.append(
        ChecklistItem(
            key="documents",
            label="Required document copies uploaded (" + ", ".join(CREDENTIAL_LABELS[c] for c in needed) + ")",
            done=not missing,
            auto=True,
            detail=("Not uploaded: " + ", ".join(missing)) if missing else None,
            fix="documents",
        )
    )

    results = latest_results(db, company, tender.id)
    if results:
        label = results[0].label
        items.append(ChecklistItem(key="eligibility", label="Eligibility checked", done=True, auto=True, detail=f"Latest result: {_LABEL_NAMES.get(label, label)} (preliminary)", fix="eligibility"))
    else:
        avail = availability(db, tender, company)
        items.append(ChecklistItem(key="eligibility", label="Eligibility checked", done=False, auto=True, detail=None if avail.available else avail.message, fix="eligibility"))

    items += [ChecklistItem(key=s.key, label=s.label, hint=s.hint, done=s.key in ticked, auto=False) for s in MANUAL_STEPS]
    return BidChecklistOut(
        tender=to_brief(tender),
        hours_left=_hours_left(tender, now),
        tracking_id=item.id if item else None,
        tracking_status=item.status if item else None,
        items=items,
        done=sum(i.done for i in items),
        total=len(items),
    )


def update_checklist(db: Session, company: Company, actor: User, tender_id: int | str, done: list[str]) -> BidChecklistOut:
    """Store the ticked manual steps. Ticking anything tracks the tender as 'preparing';
    ticking 'offer_submitted' marks it 'submitted'. Won/lost are never changed here."""
    unknown = sorted(set(done) - set(MANUAL_KEYS))
    if unknown:
        raise ValidationAppError(f"Unknown checklist step: {', '.join(unknown)}.")
    tender = get_tender(db, tender_id)
    item = db.scalar(select(TrackedTender).where(TrackedTender.company_id == company.id, TrackedTender.tender_id == tender.id))
    if item is None:
        item = TrackedTender(company_id=company.id, tender_id=tender.id, status=TrackingStatus.SAVED.value)
        db.add(item)
    item.checklist = [k for k in MANUAL_KEYS if k in set(done)]
    if item.status in (TrackingStatus.SAVED.value, TrackingStatus.PREPARING.value):
        if "offer_submitted" in item.checklist:
            item.status = TrackingStatus.SUBMITTED.value
        elif item.checklist:
            item.status = TrackingStatus.PREPARING.value
    log_company(db, company.id, actor.id, "bid_checklist_updated", f"Bid checklist {len(item.checklist)}/{len(MANUAL_KEYS)} for {short(tender.canonical_title, 60)}")
    db.commit()
    return bid_checklist(db, company, tender.id)


def deadline_alerts(db: Session, company: Company, now: datetime | None = None, within_hours: int = DEADLINE_ALERT_HOURS) -> list[DeadlineAlert]:
    """Saved or in-preparation tenders that close within ``within_hours`` (soonest first)."""
    now = now or utcnow()
    rows = db.execute(
        select(TrackedTender, Tender)
        .join(Tender, Tender.id == TrackedTender.tender_id)
        .where(
            TrackedTender.company_id == company.id,
            TrackedTender.status.in_([TrackingStatus.SAVED.value, TrackingStatus.PREPARING.value]),
            Tender.closing_at > now,
            Tender.closing_at <= now + timedelta(hours=within_hours),
        )
        .order_by(Tender.closing_at.asc())
    ).all()
    return [DeadlineAlert(tracking_id=t.id, status=t.status, hours_left=_hours_left(tender, now), tender=to_brief(tender)) for t, tender in rows]
