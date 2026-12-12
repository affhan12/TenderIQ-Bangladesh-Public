from __future__ import annotations

from .common import CamelModel, IdStr, UtcDateTime
from .tender import TenderBrief, TenderOut


class RecommendationOut(CamelModel):
    tender: TenderOut
    #: Ranking score (higher first); only meaningful for ordering.
    score: int
    reasons: list[str]


class NewTendersOut(CamelModel):
    count: int
    since: UtcDateTime
    items: list[TenderBrief]


class NotificationSettings(CamelModel):
    email_notifications: bool


class LabelAuditIn(CamelModel):
    tender_id: str
    #: Domains that fit the tender; empty list = none of the domains fits.
    domains: list[str]


class LabelAuditItem(CamelModel):
    tender_id: IdStr
    egp_tender_id: str
    title: str
    organization: str
    portal_category: str


class SourceAccuracy(CamelModel):
    source: str
    audited: int
    exact: int
    overlap: int
    exact_rate: float | None
    overlap_rate: float | None


class DomainAccuracy(CamelModel):
    domain: str
    #: Of the tenders the system gave this domain, how many the administrator agreed with.
    system_count: int
    precision: float | None
    #: Of the tenders the administrator gave this domain, how many the system also gave it.
    admin_count: int
    recall: float | None


class LabelAuditSummary(CamelModel):
    audited: int
    by_source: list[SourceAccuracy]
    by_domain: list[DomainAccuracy]
    none_fits: int
    note: str


class NotificationRunOut(CamelModel):
    dry_run: bool
    companies_checked: int
    emails: int
    deadline_reminders: int
    delivery: str
    #: Folder with the .eml files (only when no SMTP host is set and it is not a dry run).
    outbox: str | None = None
