from __future__ import annotations

from .common import CamelModel, IdStr, UtcDateTime


class TenderDomainOut(CamelModel):
    domain: str
    source: str
    score: float | None = None


class TenderOut(CamelModel):
    id: IdStr
    egp_tender_id: str
    title: str
    organization: str
    procurement_method: str
    tender_type: str
    portal_category: str
    published_at: UtcDateTime
    closing_at: UtcDateTime
    status: str
    requirement_set_status: str
    domains: list[TenderDomainOut]
    source_url: str | None = None
    #: e-GP status ("Live", "Contract Awarded", ...) when the daily scraper last saw the tender; null for CSV imports.
    portal_status: str | None = None
    #: Number of distinct titles seen for this tender ID across source rows (>1 = conflicting titles).
    title_variant_count: int = 1


class TenderSourceRecordOut(CamelModel):
    row_number: int
    title: str
    portal_category: str
    import_batch_id: IdStr | None
    created_at: UtcDateTime


class TenderDetailOut(TenderOut):
    title_variants: list[str] = []
    source_records: list[TenderSourceRecordOut] = []


class TenderBrief(CamelModel):
    id: IdStr
    egp_tender_id: str
    title: str
    organization: str
    closing_at: UtcDateTime
    status: str
    domains: list[TenderDomainOut]


class TenderFacets(CamelModel):
    procurement_methods: list[str]
    organizations: list[str]
    domains: list[str]


class DomainPredictionRequest(CamelModel):
    title: str
    description: str | None = None


class DomainScoreOut(CamelModel):
    domain: str
    margin: float


class DomainPredictionOut(CamelModel):
    cleaned_text: str
    predicted_domains: list[DomainScoreOut]
    margins: list[DomainScoreOut]
    used_description: bool
    score_type: str = "decision_margin"
    note: str = "Margins are LinearSVC decision values, not probabilities. A domain is predicted when its margin is above 0. The model was trained on titles labelled by project-defined keyword searches, not by e-GP categories."


class ModelStatusOut(CamelModel):
    loaded: bool
    sklearn_runtime: str | None
    sklearn_trained: str
    sha256_verified: bool
    labels: list[str]
    error: str | None
