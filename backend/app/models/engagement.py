"""Notification log, label-accuracy audits, company self-review of requirements and review requests."""

from __future__ import annotations

from datetime import datetime

from decimal import Decimal

from sqlalchemy import JSON, DateTime, ForeignKey, Numeric, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, BigId


class NotificationLog(Base):
    """One row per e-mail reminder already sent, so a tender's deadline reminder goes out once."""

    __tablename__ = "notification_log"
    __table_args__ = (UniqueConstraint("company_id", "kind", "tender_id"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(BigId, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)
    tender_id: Mapped[int] = mapped_column(BigId, ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class LabelAudit(Base):
    """An administrator's blind domain answer for one tender, used to measure label accuracy."""

    __tablename__ = "label_audits"

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    tender_id: Mapped[int] = mapped_column(BigId, ForeignKey("tenders.id", ondelete="CASCADE"), unique=True, nullable=False)
    #: Domains the administrator chose; empty list = none of the domains fits.
    domains: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    #: Effective domains the system showed at audit time, and where they came from (portal / rule / none).
    system_domains: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    system_source: Mapped[str] = mapped_column(String(16), nullable=False)
    created_by: Mapped[int | None] = mapped_column(BigId, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CompanyRequirementReview(Base):
    """A company's own decision on one extracted requirement (used only for that company's check)."""

    __tablename__ = "company_req_reviews"
    __table_args__ = (UniqueConstraint("company_id", "requirement_id"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(BigId, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    requirement_id: Mapped[int] = mapped_column(BigId, ForeignKey("tender_requirements.id", ondelete="CASCADE"), nullable=False)
    #: "approved" or "rejected".
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    #: The company's value when the extraction found none (BDT or years).
    value_num: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)


class ReviewRequest(Base):
    """A company asked the administrator to review a tender's requirements."""

    __tablename__ = "review_requests"
    __table_args__ = (UniqueConstraint("company_id", "tender_id"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(BigId, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    tender_id: Mapped[int] = mapped_column(BigId, ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
