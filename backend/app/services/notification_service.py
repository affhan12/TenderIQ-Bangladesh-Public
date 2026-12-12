"""E-mail digest for companies: deadline reminders for tracked tenders, new tenders in their domains
and the top recommendations. Run by ``python -m app.cli send-notifications`` (e.g. once a day).

Without an SMTP host in .env, nothing leaves the machine: each e-mail is written as an .eml file to
``<storage_dir>/outbox`` so it can be opened and shown.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from email.message import EmailMessage

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import mailer
from app.core.config import Settings
from app.core.mailer import outbox_dir
from app.domain.dates import DHAKA, utcnow
from app.models import Company, NotificationLog, Tender, User
from app.schemas.engagement import NotificationRunOut

from . import engagement_service, verification_service
from .tender_service import any_domain_filter
from .tracking_service import deadline_alerts

DEADLINE = "deadline"
FIRST_DIGEST_WINDOW = timedelta(hours=24)


def _local(dt: datetime) -> str:
    return dt.replace(tzinfo=UTC).astimezone(DHAKA).strftime("%d %b %Y %H:%M")


def _compose(settings: Settings, company: Company, email: str, alerts, new_count: int, new_items: list[Tender], recs) -> EmailMessage:  # type: ignore[no-untyped-def]
    base = settings.app_base_url.rstrip("/")
    lines = [f"Hello {company.legal_name},", ""]
    if alerts:
        lines.append("Tracked tenders closing within 3 days (submit on e-GP before the closing time):")
        lines += [f"  - {a.tender.egp_tender_id}  {a.tender.title[:90]}\n    closes {_local(a.tender.closing_at)} (Dhaka)  {base}/app/tenders/{a.tender.id}" for a in alerts]
        lines.append("")
    if new_count:
        lines.append(f"{new_count} new open tender(s) in your business domains. Newest:")
        lines += [f"  - {t.egp_tender_id}  {t.canonical_title[:90]}\n    {base}/app/tenders/{t.id}" for t in new_items]
        lines.append("")
    if recs:
        lines.append("Recommended for you:")
        lines += [f"  - {r.tender.egp_tender_id}  {r.tender.title[:90]}\n    {'; '.join(r.reasons)}" for r in recs]
        lines.append("")
    lines += [
        "Eligibility results are preliminary. TenderIQ does not submit bids; bids are submitted on the e-GP portal.",
        f"Turn these e-mails off under Settings: {base}/app/settings",
    ]
    msg = EmailMessage()
    msg["From"] = settings.mail_from
    msg["To"] = email
    subject = []
    if alerts:
        subject.append(f"{len(alerts)} deadline(s) within 3 days")
    if new_count:
        subject.append(f"{new_count} new tender(s)")
    msg["Subject"] = "TenderIQ: " + ", ".join(subject)
    msg.set_content("\n".join(lines))
    return msg


def _deliver(settings: Settings, msg: EmailMessage, company_id: int, now: datetime) -> None:
    mailer.send(settings, msg, f"digest-company{company_id}")


def run(db: Session, settings: Settings, now: datetime | None = None, *, dry_run: bool = False) -> NotificationRunOut:
    now = now or utcnow()
    rows = db.execute(
        select(Company, User.email).join(User, User.company_id == Company.id).where(Company.email_notifications.is_(True), User.is_active.is_(True)).order_by(Company.id)
    ).all()
    outbox = None if settings.smtp_host or dry_run else str(outbox_dir(settings))
    db_clock = engagement_service.db_now(db)
    emails = reminders = 0
    for company, email in rows:
        if not verification_service.is_verified(company, settings):
            continue
        sent = set(db.scalars(select(NotificationLog.tender_id).where(NotificationLog.company_id == company.id, NotificationLog.kind == DEADLINE)))
        alerts = [a for a in deadline_alerts(db, company, now) if int(a.tender.id) not in sent]
        domains = [d.domain for d in company.domains]
        new_count, new_items = 0, []
        if domains:
            since = company.last_digest_at or db_clock - FIRST_DIGEST_WINDOW
            fresh = select(Tender).where(Tender.created_at > since, Tender.closing_at > now, any_domain_filter(domains))
            new_count = db.scalar(select(func.count()).select_from(fresh.subquery())) or 0
            new_items = list(db.scalars(fresh.order_by(Tender.created_at.desc()).limit(5)))
        if not alerts and not new_count:
            continue
        recs = engagement_service.recommendations(db, company, now, limit=3)
        emails += 1
        reminders += len(alerts)
        if dry_run:
            continue
        _deliver(settings, _compose(settings, company, email, alerts, new_count, new_items, recs), company.id, now)
        for a in alerts:
            db.add(NotificationLog(company_id=company.id, kind=DEADLINE, tender_id=int(a.tender.id)))
        company.last_digest_at = db_clock
        db.commit()
    return NotificationRunOut(dry_run=dry_run, companies_checked=len(rows), emails=emails, deadline_reminders=reminders, delivery="smtp" if settings.smtp_host else "outbox", outbox=outbox)
