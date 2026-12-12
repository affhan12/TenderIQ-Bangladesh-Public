from __future__ import annotations

from decimal import Decimal

from pydantic import Field, field_validator

from app.domain.constants import DOMAINS, RequirementSetStatus, ReviewStatus

from .common import ActivityOut, CamelModel, IdStr, UtcDateTime
from .tender import TenderOut
from .engagement import NewTendersOut, RecommendationOut
from .tracking import DeadlineAlert


class CompanyDashboardOut(CamelModel):
    relevant_open_tenders: int
    matched_tenders: int
    saved_tenders: int
    tracked_applications: int
    match_overview: dict[str, int]
    recent_opportunities: list[TenderOut]
    recent_activities: list[ActivityOut]
    profile_completion: dict[str, object]
    #: Saved / in-preparation tenders closing within 72 hours (soonest first).
    deadline_alerts: list[DeadlineAlert] = []
    #: Open tenders in the company's domains ranked with reasons ("Recommended for you").
    recommendations: list[RecommendationOut] = []
    #: Tenders added since the company last marked new tenders as seen.
    new_tenders: NewTendersOut | None = None
    #: Open tenders in the company's domains closing per week (next 8 weeks, week starting Monday).
    closing_by_week: list[WeekCount] = []
    #: Tracked tenders per tracking status (all five statuses, zero included).
    tracking_by_status: list[NamedCount] = []
    #: Open tenders per business domain of the company.
    open_by_domain: list[DomainCount] = []


class DomainCount(CamelModel):
    domain: str
    count: int


class AdminDashboardOut(CamelModel):
    total_tenders: int
    open_tenders: int
    closed_tenders: int
    total_company_users: int
    active_company_users: int
    pending_requirement_reviews: int
    by_domain: list[DomainCount]
    recent_activities: list[ActivityOut]
    #: Tenders published per day, last 30 days (Dhaka time).
    published_by_day: list[DayCount] = []
    #: Requirement set status counts of all tenders.
    by_requirement_status: dict[str, int] = {}
    #: Company accounts by document verification state (verified, pending, not submitted).
    company_verification: list[NamedCount] = []


class DomainOpenClosed(CamelModel):
    domain: str
    open: int
    closed: int


class MethodCount(CamelModel):
    method: str
    count: int


class WeekCount(CamelModel):
    week_start: str
    count: int


class MatchingScope(CamelModel):
    in_scope_open: int
    with_reviewed_requirements: int


class StatisticsTotals(CamelModel):
    total: int
    open: int
    closed: int
    published_last_7_days: int
    closing_next_7_days: int
    unclassified: int
    #: Tenders collected by the daily e-GP scraper vs. imported from the research CSV.
    scraped: int
    imported: int


class DayCount(CamelModel):
    day: str
    count: int


class NamedCount(CamelModel):
    name: str
    count: int


class TenderStatisticsOut(CamelModel):
    by_domain: list[DomainOpenClosed]
    by_requirement_status: dict[str, int]
    by_procurement_method: list[MethodCount]
    closing_by_week: list[WeekCount]
    matching_scope: MatchingScope
    totals: StatisticsTotals | None = None
    #: Tenders published per day (Dhaka time), last 30 days including days without tenders.
    published_by_day: list[DayCount] = []
    #: Where each tender's domain comes from: admin, collection label (portal), keyword rule, or none.
    label_sources: list[NamedCount] = []
    #: Organizations with the most open tenders.
    top_organizations: list[NamedCount] = []
    #: Goods / Works / Services as listed by e-GP.
    by_tender_type: list[NamedCount] = []
    #: e-GP status of scraped tenders when last seen (Live, Being processed, Contract Awarded, ...).
    by_portal_status: list[NamedCount] = []


class TenderDomainUpdate(CamelModel):
    domain: str

    @field_validator("domain")
    @classmethod
    def _domain(cls, v: str) -> str:
        if v not in DOMAINS:
            raise ValueError("Unknown domain.")
        return v


class CsvInvalidRow(CamelModel):
    row: int
    reason: str


class CsvPreviewOut(CamelModel):
    file_name: str
    sha256: str
    total_rows: int
    valid_rows: int
    unique_tender_ids: int
    duplicate_ids_in_file: int
    title_conflicts: int
    already_in_database: int
    new_tenders: int
    invalid_rows: list[CsvInvalidRow]
    missing_columns: list[str]
    sample: list[dict[str, str]]
    can_import: bool
    already_imported_file: bool


class CsvImportResult(CamelModel):
    batch_id: IdStr
    inserted: int
    updated: int
    skipped: int
    invalid_rows: int
    title_conflicts: int
    model_labels_added: int
    model_status: str


class TenderDocumentOut(CamelModel):
    id: IdStr
    tender_id: IdStr
    version_no: int
    file_name: str
    size_bytes: int
    status: str
    page_count: int | None
    extraction_method: str | None
    error_message: str | None
    uploaded_at: UtcDateTime
    job_id: IdStr | None = None


class RequirementOut(CamelModel):
    id: IdStr
    tender_id: IdStr
    document_id: IdStr | None
    req_type: str
    label: str
    value_num: float | None
    source_page: int | None
    source_text: str
    mandatory: bool
    review_status: str
    reviewed_at: UtcDateTime | None


class RequirementUpdate(CamelModel):
    label: str | None = Field(default=None, min_length=2, max_length=500)
    value_num: Decimal | None = Field(default=None, ge=0)
    mandatory: bool | None = None
    review_status: ReviewStatus


class RequirementCreate(CamelModel):
    """Manual requirement added by an administrator (counts as reviewed)."""

    req_type: str
    label: str = Field(min_length=2, max_length=500)
    value_num: Decimal | None = Field(default=None, ge=0)
    source_page: int | None = Field(default=None, ge=1)
    source_text: str = Field(default="", max_length=2000)
    mandatory: bool = True


class CompanyUserRow(CamelModel):
    user_id: IdStr
    email: str
    is_active: bool
    created_at: UtcDateTime
    company_id: IdStr
    company_name: str
    profile_status: str


class UserStatusUpdate(CamelModel):
    is_active: bool


class JobOut(CamelModel):
    id: IdStr
    job_type: str
    status: str
    document_id: IdStr | None
    attempts: int
    last_error: str | None
    created_at: UtcDateTime
    finished_at: UtcDateTime | None


REQUIREMENT_SET_STATUSES = [s.value for s in RequirementSetStatus]


CompanyDashboardOut.model_rebuild()
AdminDashboardOut.model_rebuild()
