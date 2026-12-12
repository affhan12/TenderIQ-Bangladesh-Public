"""Eligibility match results (full history) and their per-requirement checks."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.constants import CheckOutcome, EvidenceQuality, MatchLabel

from .base import Base, BigId, enum_check


class TenderMatch(Base):
    """One eligibility check run. Rows are never overwritten, so history is preserved."""

    __tablename__ = "tender_matches"
    __table_args__ = (enum_check("label", MatchLabel), Index("ix_tender_matches_company_id_tender_id_computed_at", "company_id", "tender_id", "computed_at"))

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(BigId, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    tender_id: Mapped[int] = mapped_column(BigId, ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False)
    label: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(String(500), nullable=False)
    rules_version: Mapped[str] = mapped_column(String(16), nullable=False, default="1")
    #: "admin" = administrator-reviewed requirements; "self" = requirements the company reviewed itself.
    basis: Mapped[str] = mapped_column(String(16), nullable=False, default="admin", server_default="admin")
    computed_by: Mapped[int | None] = mapped_column(BigId, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    computed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    checks: Mapped[list[TenderMatchCheck]] = relationship(cascade="all, delete-orphan", lazy="selectin", order_by="TenderMatchCheck.id")


class TenderMatchCheck(Base):
    """Snapshot of one requirement check, linked to the requirement and the company evidence."""

    __tablename__ = "tender_match_checks"
    __table_args__ = (enum_check("outcome", CheckOutcome), enum_check("evidence_quality", EvidenceQuality))

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    match_id: Mapped[int] = mapped_column(BigId, ForeignKey("tender_matches.id", ondelete="CASCADE"), index=True, nullable=False)
    requirement_id: Mapped[int | None] = mapped_column(BigId, ForeignKey("tender_requirements.id", ondelete="SET NULL"), nullable=True)
    requirement_label: Mapped[str] = mapped_column(String(500), nullable=False)
    mandatory: Mapped[bool] = mapped_column(Boolean, nullable=False)
    outcome: Mapped[str] = mapped_column(String(16), nullable=False)
    evidence_quality: Mapped[str] = mapped_column(String(16), nullable=False)
    company_evidence: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    source_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
