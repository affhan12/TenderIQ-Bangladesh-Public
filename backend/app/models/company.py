"""Company profile, projects, financials, credentials, domains and documents."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String, UniqueConstraint, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.constants import CredentialType, FilePurpose

from .base import Base, BigId, TimestampMixin, enum_check

if TYPE_CHECKING:
    from .user import User

MONEY = Numeric(18, 2)


class Company(TimestampMixin, Base):
    __tablename__ = "companies"
    __table_args__ = (CheckConstraint("profile_status IN ('incomplete', 'complete')", name="profile_status_valid"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    legal_name: Mapped[str] = mapped_column(String(255), nullable=False)
    company_type: Mapped[str] = mapped_column(String(64), nullable=False)
    district: Mapped[str] = mapped_column(String(64), nullable=False)
    year_established: Mapped[int | None] = mapped_column(Integer, nullable=True)
    profile_status: Mapped[str] = mapped_column(String(16), nullable=False, default="incomplete", server_default="incomplete")
    #: Dashboard "new tenders" counts tenders added after this moment (set when the company marks them as seen).
    new_tenders_seen_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    #: Company e-mail digest (deadline reminders, new tenders, recommendations); companies can switch it off.
    email_notifications: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=true())
    #: When the last e-mail digest was sent; the next digest lists tenders added after it.
    last_digest_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    user: Mapped[User | None] = relationship(back_populates="company")
    domains: Mapped[list[CompanyDomain]] = relationship(cascade="all, delete-orphan", order_by="CompanyDomain.domain")
    projects: Mapped[list[CompanyProject]] = relationship(cascade="all, delete-orphan", order_by="CompanyProject.end_date.desc()")
    financials: Mapped[list[CompanyFinancial]] = relationship(cascade="all, delete-orphan", order_by="CompanyFinancial.fiscal_year.desc()")
    credentials: Mapped[list[CompanyCredential]] = relationship(cascade="all, delete-orphan", order_by="CompanyCredential.id")
    documents: Mapped[list[CompanyDocument]] = relationship(cascade="all, delete-orphan", order_by="CompanyDocument.uploaded_at.desc()")


class CompanyDomain(Base):
    __tablename__ = "company_domains"

    company_id: Mapped[int] = mapped_column(BigId, ForeignKey("companies.id", ondelete="CASCADE"), primary_key=True)
    domain: Mapped[str] = mapped_column(String(64), primary_key=True)


class CompanyProject(Base):
    __tablename__ = "company_projects"
    __table_args__ = (CheckConstraint("contract_value_bdt >= 0", name="contract_value_non_negative"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(BigId, ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    domain: Mapped[str] = mapped_column(String(64), nullable=False)
    contract_value_bdt: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CompanyFinancial(Base):
    __tablename__ = "company_financials"
    __table_args__ = (
        UniqueConstraint("company_id", "fiscal_year"),
        CheckConstraint("turnover_bdt >= 0 AND liquid_assets_bdt >= 0", name="amounts_non_negative"),
        CheckConstraint("data_status IN ('self_reported')", name="data_status_valid"),
    )

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(BigId, ForeignKey("companies.id", ondelete="CASCADE"), nullable=False)
    fiscal_year: Mapped[str] = mapped_column(String(7), nullable=False)  # "2024-25"
    turnover_bdt: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    liquid_assets_bdt: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    data_status: Mapped[str] = mapped_column(String(16), nullable=False, default="self_reported", server_default="self_reported")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CompanyCredential(Base):
    """Licence or certification. Proof status is derived from uploaded documents, not stored."""

    __tablename__ = "company_credentials"
    __table_args__ = (enum_check("credential_type", CredentialType),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(BigId, ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False)
    credential_type: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    issue_date: Mapped[date] = mapped_column(Date, nullable=False)
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)


class CompanyDocument(Base):
    """Supporting document. ``storage_key`` is private and never returned by the API."""

    __tablename__ = "company_documents"
    __table_args__ = (enum_check("file_purpose", FilePurpose),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    company_id: Mapped[int] = mapped_column(BigId, ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False)
    file_purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(512), nullable=False)
    uploaded_by: Mapped[int | None] = mapped_column(BigId, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
    #: Administrator review of the document: pending / approved / rejected.
    review_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", server_default="pending")
    #: Reason shown to the company when a document is rejected.
    review_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    reviewed_by: Mapped[int | None] = mapped_column(BigId, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
