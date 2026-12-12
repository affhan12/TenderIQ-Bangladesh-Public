from __future__ import annotations

from datetime import date

from .common import CamelModel, IdStr


class AwardOut(CamelModel):
    id: IdStr
    egp_tender_id: str
    title: str
    procuring_entity: str
    procurement_method: str
    district: str
    signing_date: date | None
    awarded_to: str
    #: Normalised winner name; pass it to GET /api/awards/companies?key=... for the company's profile.
    winner_key: str
    value_bdt: float | None
    domains: list[str]
    #: Title similarity to the tender being viewed (0-1); None for the tender's own award.
    similarity: float | None = None


class ValueRange(CamelModel):
    p25: float
    median: float
    p75: float


class WinnerCount(CamelModel):
    name: str
    winner_key: str
    contracts: int
    total_value_bdt: float


class LabelCount(CamelModel):
    label: str
    contracts: int


class MethodCount(CamelModel):
    method: str
    contracts: int


class AwardDataInfo(CamelModel):
    total_awards: int
    first_signing_date: date | None
    last_signing_date: date | None
    source: str = "e-GP eContracts (Awarded Contracts), public list"


class TenderAwardInsightsOut(CamelModel):
    """'Who usually wins' for one tender: its own award (if listed) and similar past awards."""

    own_awards: list[AwardOut]
    similar_awards: list[AwardOut]
    typical_value: ValueRange | None
    frequent_winners: list[WinnerCount]
    methods: list[MethodCount]
    data: AwardDataInfo
    note: str


class DomainMarketOut(CamelModel):
    domain: str
    contracts: int
    companies: int
    typical_value: ValueRange | None
    top5_share: float
    top_winners: list[WinnerCount]
    methods: list[MethodCount]


class MarketInsightsOut(CamelModel):
    domains: list[DomainMarketOut]
    data: AwardDataInfo
    note: str


class AwardImportOut(CamelModel):
    rows_read: int
    inserted: int
    already_present: int
    duplicates_in_file: int
    invalid_rows: int


class CompanyAwardProfileOut(CamelModel):
    """A winning company's record in the e-GP award list (winners only; no bids or losses are known)."""

    name: str
    winner_key: str
    other_spellings: list[str]
    contracts: int
    total_value_bdt: float
    typical_value: ValueRange | None
    first_signing_date: date | None
    last_signing_date: date | None
    domains: list[LabelCount]
    procuring_entities: list[LabelCount]
    districts: list[LabelCount]
    methods: list[MethodCount]
    awards: list[AwardOut]
    data: AwardDataInfo
    note: str


class AwardOverviewOut(CamelModel):
    """Market overview of one domain, or of every award when ``domain`` is None."""

    domain: str | None
    contracts: int
    companies: int
    total_value_bdt: float
    typical_value: ValueRange | None
    top5_share: float
    value_bands: list[LabelCount]
    methods: list[MethodCount]
    domains: list[LabelCount]
    top_winners: list[WinnerCount]
    ministries: list[LabelCount]
    districts: list[LabelCount]
    data: AwardDataInfo
    note: str
