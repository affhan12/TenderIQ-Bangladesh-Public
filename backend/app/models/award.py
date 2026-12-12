"""Contract awards from the public e-GP eContracts (Awarded Contracts) list."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, BigId


class ContractAward(Base):
    __tablename__ = "contract_awards"
    __table_args__ = (
        Index("ix_contract_awards_egp_tender_id", "egp_tender_id"),
        Index("ix_contract_awards_winner_key", "winner_key"),
        Index("ix_contract_awards_signing_date", "signing_date"),
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    #: SHA-256 of tender ID, winner, value and signing date; makes re-imports skip known awards.
    row_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    egp_tender_id: Mapped[str] = mapped_column(String(16), nullable=False)
    title: Mapped[str] = mapped_column(String(1000), nullable=False)
    ministry: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    procuring_entity: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    procurement_method: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    district: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    signing_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    awarded_to: Mapped[str] = mapped_column(String(500), nullable=False)
    #: Normalised winner name used for grouping (see app.domain.awards.normalize_company).
    winner_key: Mapped[str] = mapped_column(String(255), nullable=False)
    value_bdt: Mapped[float | None] = mapped_column(Float, nullable=True)
    #: Domains joined with "; " — released-model labels from the award notebook, or "Other".
    domains: Mapped[str] = mapped_column(String(255), nullable=False, default="Other")
    source_file: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
