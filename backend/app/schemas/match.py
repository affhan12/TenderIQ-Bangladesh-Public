from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import Field

from .common import CamelModel, IdStr, UtcDateTime
from .tender import TenderBrief


class MatchCheckOut(CamelModel):
    id: IdStr
    requirement_id: IdStr | None
    requirement_label: str
    mandatory: bool
    outcome: str
    evidence_quality: str
    company_evidence: str
    evidence_ref: str | None
    explanation: str
    source_page: int | None


class MatchResultOut(CamelModel):
    id: IdStr
    tender_id: IdStr
    tender: TenderBrief
    label: str
    summary: str
    computed_at: UtcDateTime
    checks: list[MatchCheckOut]
    #: "admin" = administrator-reviewed requirements; "self" = requirements the company reviewed itself.
    basis: str = "admin"
    preliminary: bool = True
    disclaimer: str = (
        "Preliminary result based on the company profile and administrator-reviewed requirements. It does not guarantee eligibility or tender success; confirm against the official tender document."
    )


class EligibilityAvailability(CamelModel):
    available: bool
    reason: str | None = None
    message: str | None = None
    #: Which requirements a check would use: "admin" or "self" (company-reviewed); None when not available.
    basis: str | None = None
    #: True when the company may upload the tender PDF and review the requirements itself.
    self_review_possible: bool = False


class SelfReviewItem(CamelModel):
    requirement_id: IdStr
    req_type: str
    label: str
    value_num: float | None
    source_page: int | None
    source_text: str
    mandatory: bool
    #: The administrator's status for this requirement (proposed / approved / edited).
    admin_status: str
    #: The company's decision: approved / rejected, or None when not decided yet.
    decision: str | None
    company_value: float | None
    #: Money and years requirements need a value before they can be approved.
    needs_value: bool


class SelfReviewOut(CamelModel):
    tender_id: IdStr
    #: Latest tender PDF: uploaded / extracting / extracted / failed, or None when there is none.
    document_status: str | None
    document_error: str | None
    admin_complete: bool
    requested: bool
    items: list[SelfReviewItem]
    #: Every item decided and at least one approved: the company can run a self-reviewed check.
    ready: bool


class SelfReviewDecision(CamelModel):
    requirement_id: str
    decision: Literal["approved", "rejected"]
    value_num: Decimal | None = Field(default=None, ge=0)


class SelfReviewIn(CamelModel):
    items: list[SelfReviewDecision]


class ReviewRequestRow(CamelModel):
    tender: TenderBrief
    requests: int
    latest_request_at: UtcDateTime
    requirement_set_status: str
    has_document: bool
