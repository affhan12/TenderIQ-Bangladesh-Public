from __future__ import annotations

from app.domain.constants import TrackingStatus

from .common import CamelModel, IdStr, UtcDateTime
from .tender import TenderBrief


class TrackRequest(CamelModel):
    tender_id: str


class TrackingUpdate(CamelModel):
    status: TrackingStatus


class TrackedTenderOut(CamelModel):
    id: IdStr
    tender_id: IdStr
    tender: TenderBrief
    status: str
    updated_at: UtcDateTime


class ChecklistItem(CamelModel):
    key: str
    label: str
    done: bool
    #: True when TenderIQ works the item out itself (profile, documents, eligibility); False when the company ticks it.
    auto: bool
    hint: str | None = None
    detail: str | None = None
    #: Where the company can fix an automatic item: "profile", "documents" or "eligibility".
    fix: str | None = None


class BidChecklistOut(CamelModel):
    tender: TenderBrief
    hours_left: int
    tracking_id: IdStr | None
    tracking_status: str | None
    items: list[ChecklistItem]
    done: int
    total: int


class BidChecklistUpdate(CamelModel):
    done: list[str]


class DeadlineAlert(CamelModel):
    tracking_id: IdStr
    status: str
    hours_left: int
    tender: TenderBrief
