"""Initial TenderIQ schema.

Creates every table used by the MVP. It only creates new tables; it never drops or
alters existing data. Run on an empty ``tenderiq_db`` (see README → Database setup).

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-15
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

BigId = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
LongText = sa.Text().with_variant(mysql.LONGTEXT(), "mysql")
MONEY = sa.Numeric(18, 2)
NOW = sa.func.now()


def _in(column: str, *values: str) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(), server_default=NOW, nullable=False),
        sa.Column("updated_at", sa.DateTime(), server_default=NOW, nullable=False),
    ]


DOMAIN_SOURCES = ("portal", "model", "admin")
REQ_SET = ("no_document", "extracting", "pending_review", "complete")
DOC_STATUS = ("uploaded", "extracting", "extracted", "failed")
REQ_TYPES = ("experience_years", "similar_contract", "turnover", "liquid_assets", "trade_licence", "tax_certificate", "vat_registration", "certification")
REVIEW = ("proposed", "approved", "edited", "rejected")
CRED_TYPES = ("trade_licence", "tax_certificate", "vat_registration", "certification")
PURPOSES = ("trade_licence", "tax_certificate", "vat_registration", "certification", "financial_statement", "experience_certificate", "other")


def upgrade() -> None:
    op.create_table(
        "companies",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("legal_name", sa.String(255), nullable=False),
        sa.Column("company_type", sa.String(64), nullable=False),
        sa.Column("district", sa.String(64), nullable=False),
        sa.Column("year_established", sa.Integer(), nullable=True),
        sa.Column("profile_status", sa.String(16), server_default="incomplete", nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_companies"),
        sa.CheckConstraint(_in("profile_status", "incomplete", "complete"), name="ck_companies_profile_status_valid"),
    )
    op.create_table(
        "users",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(32), nullable=False),
        sa.Column("company_id", BigId, nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default="1", nullable=False),
        sa.Column("last_login_at", sa.DateTime(), nullable=True),
        sa.Column("password_changed_at", sa.DateTime(), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.UniqueConstraint("company_id", name="uq_users_company_id"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_users_company_id_companies", ondelete="RESTRICT"),
        sa.CheckConstraint(_in("role", "company_user", "admin"), name="ck_users_role_valid"),
    )
    op.create_table(
        "refresh_tokens",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("user_id", BigId, nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("family_id", sa.String(32), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("revoked_at", sa.DateTime(), nullable=True),
        sa.Column("replaced_by_id", BigId, nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=NOW, nullable=False),
        sa.Column("user_agent", sa.String(255), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_refresh_tokens"),
        sa.UniqueConstraint("token_hash", name="uq_refresh_tokens_token_hash"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_refresh_tokens_user_id_users", ondelete="CASCADE"),
    )
    op.create_index("ix_refresh_tokens_user_id_family_id", "refresh_tokens", ["user_id", "family_id"])
    op.create_table(
        "login_attempts",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("ip_address", sa.String(64), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_login_attempts"),
    )
    op.create_index("ix_login_attempts_email_created_at", "login_attempts", ["email", "created_at"])

    op.create_table(
        "company_domains",
        sa.Column("company_id", BigId, nullable=False),
        sa.Column("domain", sa.String(64), nullable=False),
        sa.PrimaryKeyConstraint("company_id", "domain", name="pk_company_domains"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_company_domains_company_id_companies", ondelete="CASCADE"),
    )
    op.create_table(
        "company_projects",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("company_id", BigId, nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("domain", sa.String(64), nullable=False),
        sa.Column("contract_value_bdt", MONEY, nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_company_projects"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_company_projects_company_id_companies", ondelete="CASCADE"),
        sa.CheckConstraint("contract_value_bdt >= 0", name="ck_company_projects_contract_value_non_negative"),
    )
    op.create_index("ix_company_projects_company_id", "company_projects", ["company_id"])
    op.create_table(
        "company_financials",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("company_id", BigId, nullable=False),
        sa.Column("fiscal_year", sa.String(7), nullable=False),
        sa.Column("turnover_bdt", MONEY, nullable=False),
        sa.Column("liquid_assets_bdt", MONEY, nullable=False),
        sa.Column("data_status", sa.String(16), server_default="self_reported", nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_company_financials"),
        sa.UniqueConstraint("company_id", "fiscal_year", name="uq_company_financials_company_id_fiscal_year"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_company_financials_company_id_companies", ondelete="CASCADE"),
        sa.CheckConstraint("turnover_bdt >= 0 AND liquid_assets_bdt >= 0", name="ck_company_financials_amounts_non_negative"),
        sa.CheckConstraint(_in("data_status", "self_reported"), name="ck_company_financials_data_status_valid"),
    )
    op.create_table(
        "company_credentials",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("company_id", BigId, nullable=False),
        sa.Column("credential_type", sa.String(32), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("issue_date", sa.Date(), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_company_credentials"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_company_credentials_company_id_companies", ondelete="CASCADE"),
        sa.CheckConstraint(_in("credential_type", *CRED_TYPES), name="ck_company_credentials_credential_type_valid"),
    )
    op.create_index("ix_company_credentials_company_id", "company_credentials", ["company_id"])
    op.create_table(
        "company_documents",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("company_id", BigId, nullable=False),
        sa.Column("file_purpose", sa.String(32), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("storage_key", sa.String(512), nullable=False),
        sa.Column("uploaded_by", BigId, nullable=True),
        sa.Column("uploaded_at", sa.DateTime(), server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_company_documents"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_company_documents_company_id_companies", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], name="fk_company_documents_uploaded_by_users", ondelete="SET NULL"),
        sa.CheckConstraint(_in("file_purpose", *PURPOSES), name="ck_company_documents_file_purpose_valid"),
    )
    op.create_index("ix_company_documents_company_id", "company_documents", ["company_id"])

    op.create_table(
        "import_batches",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("file_name", sa.String(255), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("total_rows", sa.Integer(), nullable=False),
        sa.Column("valid_rows", sa.Integer(), nullable=False),
        sa.Column("invalid_rows", sa.Integer(), nullable=False),
        sa.Column("inserted", sa.Integer(), nullable=False),
        sa.Column("updated", sa.Integer(), nullable=False),
        sa.Column("skipped", sa.Integer(), nullable=False),
        sa.Column("title_conflicts", sa.Integer(), nullable=False),
        sa.Column("imported_by", BigId, nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_import_batches"),
        sa.ForeignKeyConstraint(["imported_by"], ["users.id"], name="fk_import_batches_imported_by_users", ondelete="SET NULL"),
    )
    op.create_index("ix_import_batches_sha256", "import_batches", ["sha256"])
    op.create_table(
        "tenders",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("egp_tender_id", sa.String(16), nullable=False),
        sa.Column("canonical_title", sa.Text(), nullable=False),
        sa.Column("organization", sa.String(512), nullable=False),
        sa.Column("procurement_method", sa.String(64), nullable=False),
        sa.Column("tender_type", sa.String(64), nullable=False),
        sa.Column("portal_category", sa.String(128), nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=False),
        sa.Column("closing_at", sa.DateTime(), nullable=False),
        sa.Column("source_url", sa.String(1024), nullable=True),
        sa.Column("requirement_set_status", sa.String(32), server_default="no_document", nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_tenders"),
        sa.UniqueConstraint("egp_tender_id", name="uq_tenders_egp_tender_id"),
        sa.CheckConstraint(_in("requirement_set_status", *REQ_SET), name="ck_tenders_requirement_set_status_valid"),
    )
    op.create_index("ix_tenders_closing_at", "tenders", ["closing_at"])
    op.create_index("ix_tenders_published_at", "tenders", ["published_at"])
    op.create_index("ix_tenders_procurement_method", "tenders", ["procurement_method"])
    op.create_index("ix_tenders_organization", "tenders", ["organization"])
    op.create_table(
        "tender_source_records",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("tender_id", BigId, nullable=False),
        sa.Column("import_batch_id", BigId, nullable=True),
        sa.Column("row_number", sa.Integer(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("portal_category", sa.String(128), nullable=False),
        sa.Column("row_hash", sa.String(64), nullable=False),
        sa.Column("raw_row", LongText, nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_tender_source_records"),
        sa.UniqueConstraint("tender_id", "row_hash", name="uq_tender_source_records_tender_id_row_hash"),
        sa.ForeignKeyConstraint(["tender_id"], ["tenders.id"], name="fk_tender_source_records_tender_id_tenders", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["import_batch_id"], ["import_batches.id"], name="fk_tender_source_records_import_batch_id_import_batches", ondelete="SET NULL"),
    )
    op.create_table(
        "tender_domains",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("tender_id", BigId, nullable=False),
        sa.Column("domain", sa.String(64), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("created_by", BigId, nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_tender_domains"),
        sa.UniqueConstraint("tender_id", "domain", "source", name="uq_tender_domains_tender_id_domain_source"),
        sa.ForeignKeyConstraint(["tender_id"], ["tenders.id"], name="fk_tender_domains_tender_id_tenders", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_tender_domains_created_by_users", ondelete="SET NULL"),
        sa.CheckConstraint(_in("source", *DOMAIN_SOURCES), name="ck_tender_domains_source_valid"),
    )
    op.create_index("ix_tender_domains_domain_source", "tender_domains", ["domain", "source"])
    op.create_table(
        "tender_documents",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("tender_id", BigId, nullable=False),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("storage_key", sa.String(512), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("extraction_method", sa.String(16), nullable=True),
        sa.Column("error_message", sa.String(1000), nullable=True),
        sa.Column("uploaded_by", BigId, nullable=True),
        sa.Column("uploaded_at", sa.DateTime(), server_default=NOW, nullable=False),
        sa.Column("extracted_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_tender_documents"),
        sa.UniqueConstraint("tender_id", "version_no", name="uq_tender_documents_tender_id_version_no"),
        sa.ForeignKeyConstraint(["tender_id"], ["tenders.id"], name="fk_tender_documents_tender_id_tenders", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by"], ["users.id"], name="fk_tender_documents_uploaded_by_users", ondelete="SET NULL"),
        sa.CheckConstraint(_in("status", *DOC_STATUS), name="ck_tender_documents_status_valid"),
    )
    op.create_table(
        "tender_document_pages",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("document_id", BigId, nullable=False),
        sa.Column("page_no", sa.Integer(), nullable=False),
        sa.Column("method", sa.String(8), nullable=False),
        sa.Column("text", LongText, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_tender_document_pages"),
        sa.UniqueConstraint("document_id", "page_no", name="uq_tender_document_pages_document_id_page_no"),
        sa.ForeignKeyConstraint(["document_id"], ["tender_documents.id"], name="fk_tender_document_pages_document_id_tender_documents", ondelete="CASCADE"),
    )
    op.create_table(
        "tender_requirements",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("tender_id", BigId, nullable=False),
        sa.Column("document_id", BigId, nullable=True),
        sa.Column("req_type", sa.String(32), nullable=False),
        sa.Column("label", sa.String(500), nullable=False),
        sa.Column("value_num", sa.Numeric(18, 2), nullable=True),
        sa.Column("source_page", sa.Integer(), nullable=True),
        sa.Column("source_text", sa.Text(), nullable=False),
        sa.Column("mandatory", sa.Boolean(), server_default="1", nullable=False),
        sa.Column("review_status", sa.String(16), nullable=False),
        sa.Column("extracted_by", sa.String(16), server_default="rules", nullable=False),
        sa.Column("reviewed_by", BigId, nullable=True),
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_tender_requirements"),
        sa.ForeignKeyConstraint(["tender_id"], ["tenders.id"], name="fk_tender_requirements_tender_id_tenders", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["tender_documents.id"], name="fk_tender_requirements_document_id_tender_documents", ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"], name="fk_tender_requirements_reviewed_by_users", ondelete="SET NULL"),
        sa.CheckConstraint(_in("req_type", *REQ_TYPES), name="ck_tender_requirements_req_type_valid"),
        sa.CheckConstraint(_in("review_status", *REVIEW), name="ck_tender_requirements_review_status_valid"),
    )
    op.create_index("ix_tender_requirements_tender_id_review_status", "tender_requirements", ["tender_id", "review_status"])

    op.create_table(
        "tender_matches",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("company_id", BigId, nullable=False),
        sa.Column("tender_id", BigId, nullable=False),
        sa.Column("label", sa.String(32), nullable=False),
        sa.Column("summary", sa.String(500), nullable=False),
        sa.Column("rules_version", sa.String(16), nullable=False),
        sa.Column("computed_by", BigId, nullable=True),
        sa.Column("computed_at", sa.DateTime(), server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_tender_matches"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_tender_matches_company_id_companies", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tender_id"], ["tenders.id"], name="fk_tender_matches_tender_id_tenders", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["computed_by"], ["users.id"], name="fk_tender_matches_computed_by_users", ondelete="SET NULL"),
        sa.CheckConstraint(_in("label", "relevant", "possibly_relevant", "not_eligible"), name="ck_tender_matches_label_valid"),
    )
    op.create_index("ix_tender_matches_company_id_tender_id_computed_at", "tender_matches", ["company_id", "tender_id", "computed_at"])
    op.create_table(
        "tender_match_checks",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("match_id", BigId, nullable=False),
        sa.Column("requirement_id", BigId, nullable=True),
        sa.Column("requirement_label", sa.String(500), nullable=False),
        sa.Column("mandatory", sa.Boolean(), nullable=False),
        sa.Column("outcome", sa.String(16), nullable=False),
        sa.Column("evidence_quality", sa.String(16), nullable=False),
        sa.Column("company_evidence", sa.Text(), nullable=False),
        sa.Column("evidence_ref", sa.String(255), nullable=True),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("source_page", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_tender_match_checks"),
        sa.ForeignKeyConstraint(["match_id"], ["tender_matches.id"], name="fk_tender_match_checks_match_id_tender_matches", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requirement_id"], ["tender_requirements.id"], name="fk_tender_match_checks_requirement_id_tender_requirements", ondelete="SET NULL"),
        sa.CheckConstraint(_in("outcome", "pass", "fail", "missing", "unverified"), name="ck_tender_match_checks_outcome_valid"),
        sa.CheckConstraint(_in("evidence_quality", "none", "self_reported", "proof_uploaded"), name="ck_tender_match_checks_evidence_quality_valid"),
    )
    op.create_index("ix_tender_match_checks_match_id", "tender_match_checks", ["match_id"])
    op.create_table(
        "tracked_tenders",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("company_id", BigId, nullable=False),
        sa.Column("tender_id", BigId, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_tracked_tenders"),
        sa.UniqueConstraint("company_id", "tender_id", name="uq_tracked_tenders_company_id_tender_id"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_tracked_tenders_company_id_companies", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tender_id"], ["tenders.id"], name="fk_tracked_tenders_tender_id_tenders", ondelete="CASCADE"),
        sa.CheckConstraint(_in("status", "saved", "preparing", "submitted", "won", "lost"), name="ck_tracked_tenders_status_valid"),
    )
    op.create_index("ix_tracked_tenders_tender_id", "tracked_tenders", ["tender_id"])
    op.create_table(
        "jobs",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("job_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("document_id", BigId, nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("run_after", sa.DateTime(), server_default=NOW, nullable=False),
        sa.Column("locked_by", sa.String(64), nullable=True),
        sa.Column("locked_at", sa.DateTime(), nullable=True),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=NOW, nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_jobs"),
        sa.ForeignKeyConstraint(["document_id"], ["tender_documents.id"], name="fk_jobs_document_id_tender_documents", ondelete="CASCADE"),
        sa.CheckConstraint(_in("status", "queued", "running", "succeeded", "failed"), name="ck_jobs_status_valid"),
        sa.CheckConstraint(_in("job_type", "pdf_extraction"), name="ck_jobs_job_type_valid"),
    )
    op.create_index("ix_jobs_status_run_after", "jobs", ["status", "run_after"])
    op.create_index("ix_jobs_document_id", "jobs", ["document_id"])
    op.create_table(
        "activities",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("scope", sa.String(16), nullable=False),
        sa.Column("company_id", BigId, nullable=True),
        sa.Column("actor_user_id", BigId, nullable=True),
        sa.Column("kind", sa.String(48), nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=NOW, nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_activities"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_activities_company_id_companies", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], name="fk_activities_actor_user_id_users", ondelete="SET NULL"),
    )
    op.create_index("ix_activities_scope_company_id_created_at", "activities", ["scope", "company_id", "created_at"])


def downgrade() -> None:
    """Drop every table created above. Destroys data — only for a disposable development database."""
    for table in (
        "activities",
        "jobs",
        "tracked_tenders",
        "tender_match_checks",
        "tender_matches",
        "tender_requirements",
        "tender_document_pages",
        "tender_documents",
        "tender_domains",
        "tender_source_records",
        "tenders",
        "import_batches",
        "company_documents",
        "company_credentials",
        "company_financials",
        "company_projects",
        "company_domains",
        "login_attempts",
        "refresh_tokens",
        "users",
        "companies",
    ):
        op.drop_table(table)
