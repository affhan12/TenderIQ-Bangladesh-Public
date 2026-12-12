"""Tenders, provenance, domains, documents, pages and requirements."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.constants import DocumentStatus, DomainSource, RequirementSetStatus, RequirementType, ReviewStatus

from .base import Base, BigId, LongText, TimestampMixin, enum_check


class ImportBatch(Base):
    """One CSV import run (provenance for tender_source_records)."""

    __tablename__ = "import_batches"

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    valid_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    invalid_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    inserted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    skipped: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    title_conflicts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    imported_by: Mapped[int | None] = mapped_column(BigId, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class Tender(TimestampMixin, Base):
    __tablename__ = "tenders"
    __table_args__ = (
        enum_check("requirement_set_status", RequirementSetStatus),
        Index("ix_tenders_closing_at", "closing_at"),
        Index("ix_tenders_published_at", "published_at"),
        Index("ix_tenders_procurement_method", "procurement_method"),
        Index("ix_tenders_organization", "organization"),
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    egp_tender_id: Mapped[str] = mapped_column(String(16), unique=True, nullable=False)
    canonical_title: Mapped[str] = mapped_column(Text, nullable=False)
    organization: Mapped[str] = mapped_column(String(512), nullable=False)
    procurement_method: Mapped[str] = mapped_column(String(64), nullable=False)
    tender_type: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    portal_category: Mapped[str] = mapped_column(String(128), nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    closing_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    requirement_set_status: Mapped[str] = mapped_column(String(32), nullable=False, default=RequirementSetStatus.NO_DOCUMENT.value, server_default=RequirementSetStatus.NO_DOCUMENT.value)
    #: Status shown by the e-GP search (e.g. "Live", "Contract Awarded") when the scraper last saw the tender; NULL for CSV imports.
    portal_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    portal_status_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    domains: Mapped[list[TenderDomain]] = relationship(cascade="all, delete-orphan", lazy="selectin", order_by="TenderDomain.id")
    source_records: Mapped[list[TenderSourceRecord]] = relationship(cascade="all, delete-orphan", order_by="TenderSourceRecord.id")


class TenderSourceRecord(Base):
    """Every imported CSV row for a tender, kept verbatim (duplicates and title conflicts included)."""

    __tablename__ = "tender_source_records"
    __table_args__ = (UniqueConstraint("tender_id", "row_hash"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    tender_id: Mapped[int] = mapped_column(BigId, ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False)
    import_batch_id: Mapped[int | None] = mapped_column(BigId, ForeignKey("import_batches.id", ondelete="SET NULL"), nullable=True)
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    portal_category: Mapped[str] = mapped_column(String(128), nullable=False)
    row_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    raw_row: Mapped[str] = mapped_column(LongText, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class TenderDomain(Base):
    """Domain labels by source. Filtering/matching use admin labels if any exist, else collection labels (source "portal"),
    else keyword-rule labels (source "rule", tenders from the daily scraper). Model labels are suggestions only."""

    __tablename__ = "tender_domains"
    __table_args__ = (
        UniqueConstraint("tender_id", "domain", "source"),
        enum_check("source", DomainSource),
        Index("ix_tender_domains_domain_source", "domain", "source"),
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    tender_id: Mapped[int] = mapped_column(BigId, ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False)
    domain: Mapped[str] = mapped_column(String(64), nullable=False)
    source: Mapped[str] = mapped_column(String(16), nullable=False)
    #: LinearSVC decision margin for model labels (not a probability); NULL otherwise.
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_by: Mapped[int | None] = mapped_column(BigId, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class TenderDocument(Base):
    """Uploaded tender PDF. ``storage_key`` is private and never returned by the API."""

    __tablename__ = "tender_documents"
    __table_args__ = (UniqueConstraint("tender_id", "version_no"), enum_check("status", DocumentStatus))

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    tender_id: Mapped[int] = mapped_column(BigId, ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False)
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extraction_method: Mapped[str | None] = mapped_column(String(16), nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    uploaded_by: Mapped[int | None] = mapped_column(BigId, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    extracted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class TenderDocumentPage(Base):
    __tablename__ = "tender_document_pages"
    __table_args__ = (UniqueConstraint("document_id", "page_no"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    document_id: Mapped[int] = mapped_column(BigId, ForeignKey("tender_documents.id", ondelete="CASCADE"), nullable=False)
    page_no: Mapped[int] = mapped_column(Integer, nullable=False)
    method: Mapped[str] = mapped_column(String(8), nullable=False)
    text: Mapped[str] = mapped_column(LongText, nullable=False)


class TenderRequirement(TimestampMixin, Base):
    __tablename__ = "tender_requirements"
    __table_args__ = (
        enum_check("req_type", RequirementType),
        enum_check("review_status", ReviewStatus),
        Index("ix_tender_requirements_tender_id_review_status", "tender_id", "review_status"),
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    tender_id: Mapped[int] = mapped_column(BigId, ForeignKey("tenders.id", ondelete="CASCADE"), nullable=False)
    document_id: Mapped[int | None] = mapped_column(BigId, ForeignKey("tender_documents.id", ondelete="SET NULL"), nullable=True)
    req_type: Mapped[str] = mapped_column(String(32), nullable=False)
    label: Mapped[str] = mapped_column(String(500), nullable=False)
    value_num: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    source_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_text: Mapped[str] = mapped_column(Text, nullable=False, default="")
    mandatory: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="1")
    review_status: Mapped[str] = mapped_column(String(16), nullable=False, default=ReviewStatus.PROPOSED.value)
    extracted_by: Mapped[str] = mapped_column(String(16), nullable=False, default="rules", server_default="rules")
    reviewed_by: Mapped[int | None] = mapped_column(BigId, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
