"""Blind label-accuracy check: an administrator labels a random sample of tenders without seeing the
system's domains; the answers are compared with the labels the system had (collection or keyword rule)."""

from __future__ import annotations

import random
from typing import Literal

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.core.errors import ValidationAppError
from app.domain.constants import DOMAINS, DomainSource
from app.models import LabelAudit, Tender, TenderDomain, User
from app.schemas.engagement import DomainAccuracy, LabelAuditItem, LabelAuditSummary, SourceAccuracy

from .activity import log_admin
from .tender_service import effective_domains, get_tender

AuditSource = Literal["rule", "portal", "any"]


def _has(source: DomainSource):  # type: ignore[no-untyped-def]
    return exists().where(TenderDomain.tender_id == Tender.id, TenderDomain.source == source.value)


def system_source(tender: Tender) -> str:
    sources = {d.source for d in tender.domains}
    for s in (DomainSource.ADMIN, DomainSource.PORTAL, DomainSource.RULE):
        if s.value in sources:
            return s.value
    return "none"


def next_items(db: Session, count: int = 10, source: AuditSource = "rule", seed: int | None = None) -> list[LabelAuditItem]:
    """A random sample of tenders not yet audited and not corrected by an administrator."""
    audited = select(LabelAudit.tender_id)
    stmt = select(Tender.id).where(Tender.id.not_in(audited), ~_has(DomainSource.ADMIN))
    if source == "rule":
        stmt = stmt.where(~_has(DomainSource.PORTAL))
    elif source == "portal":
        stmt = stmt.where(_has(DomainSource.PORTAL))
    ids = list(db.scalars(stmt))
    picked = random.Random(seed).sample(ids, min(count, len(ids)))
    tenders = db.scalars(select(Tender).where(Tender.id.in_(picked))).all() if picked else []
    by_id = {t.id: t for t in tenders}
    return [LabelAuditItem(tender_id=i, egp_tender_id=by_id[i].egp_tender_id, title=by_id[i].canonical_title, organization=by_id[i].organization, portal_category=by_id[i].portal_category) for i in picked]


def submit(db: Session, admin: User, tender_id: int | str, domains: list[str]) -> None:
    unknown = sorted(set(domains) - set(DOMAINS))
    if unknown:
        raise ValidationAppError(f"Unknown domain: {', '.join(unknown)}.")
    tender = get_tender(db, tender_id)
    audit = db.scalar(select(LabelAudit).where(LabelAudit.tender_id == tender.id)) or LabelAudit(tender_id=tender.id)
    audit.domains = sorted(set(domains))
    audit.system_domains = sorted(effective_domains(tender))
    audit.system_source = system_source(tender)
    audit.created_by = admin.id
    db.add(audit)
    log_admin(db, admin.id, "label_audited", f"Label check for tender {tender.egp_tender_id}: {', '.join(audit.domains) or 'none fits'}")
    db.commit()


def _rate(n: int, d: int) -> float | None:
    return round(n / d, 3) if d else None


def summary(db: Session) -> LabelAuditSummary:
    audits = list(db.scalars(select(LabelAudit)))
    by_source: dict[str, list[int]] = {}
    sys_count = dict.fromkeys(DOMAINS, 0)
    sys_agree = dict.fromkeys(DOMAINS, 0)
    adm_count = dict.fromkeys(DOMAINS, 0)
    adm_found = dict.fromkeys(DOMAINS, 0)
    for a in audits:
        sys_set, adm_set = set(a.system_domains), set(a.domains)
        exact = sys_set == adm_set
        overlap = bool(sys_set & adm_set) or (not sys_set and not adm_set)
        row = by_source.setdefault(a.system_source, [0, 0, 0])
        row[0] += 1
        row[1] += exact
        row[2] += overlap
        for d in sys_set & set(DOMAINS):
            sys_count[d] += 1
            sys_agree[d] += d in adm_set
        for d in adm_set & set(DOMAINS):
            adm_count[d] += 1
            adm_found[d] += d in sys_set
    sources = [SourceAccuracy(source=s, audited=n, exact=e, overlap=o, exact_rate=_rate(e, n), overlap_rate=_rate(o, n)) for s, (n, e, o) in sorted(by_source.items())]
    if audits:
        n, e, o = len(audits), sum(r[1] for r in by_source.values()), sum(r[2] for r in by_source.values())
        sources.append(SourceAccuracy(source="all", audited=n, exact=e, overlap=o, exact_rate=_rate(e, n), overlap_rate=_rate(o, n)))
    domains = [
        DomainAccuracy(domain=d, system_count=sys_count[d], precision=_rate(sys_agree[d], sys_count[d]), admin_count=adm_count[d], recall=_rate(adm_found[d], adm_count[d]))
        for d in DOMAINS
        if sys_count[d] or adm_count[d]
    ]
    return LabelAuditSummary(
        audited=len(audits),
        by_source=sources,
        by_domain=domains,
        none_fits=sum(1 for a in audits if not a.domains),
        note=(
            "Blind check: the administrator answers without seeing the system's domains. Exact = the same set of domains; "
            "overlap = at least one domain in common. Rates come from a sample, so with fewer than about 100 checks per source they are rough estimates."
        ),
    )


def audited_count(db: Session) -> int:
    return db.scalar(select(func.count(LabelAudit.id))) or 0
