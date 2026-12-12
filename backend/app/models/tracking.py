"""Saved / tracked tenders (one record per company and tender; status changes in place)."""

from __future__ import annotations

from sqlalchemy import JSON, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.constants import TrackingStatus

from .base import Base, BigId, TimestampMixin, enum_check


class TrackedTender(TimestampMixin, Base):
    __tablename__ = "tracked_tenders"
    __table_args__ = (UniqueConstraint("company_id", "tender_id"), enum_check("status", TrackingStatus))

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(BigId, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    tender_id: Mapped[int] = mapped_column(BigId, ForeignKey("tenders.id", ondelete="CASCADE"), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default=TrackingStatus.SAVED.value)
    #: Keys of the manual bid-preparation steps the company has ticked (see app.domain.bid_checklist).
    checklist: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)
