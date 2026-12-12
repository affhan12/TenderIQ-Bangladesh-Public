"""Administrator review of company documents (company verification).

Adds review_status (existing documents: pending), review_note, reviewed_by and reviewed_at
to ``company_documents``.

Revision ID: 0009_document_review
Revises: 0008_email_otp
Create Date: 2026-12-06
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0009_document_review"
down_revision = "0008_email_otp"
branch_labels = None
depends_on = None

BigId = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    with op.batch_alter_table("company_documents") as batch:
        batch.add_column(sa.Column("review_status", sa.String(16), nullable=False, server_default="pending"))
        batch.add_column(sa.Column("review_note", sa.String(500), nullable=True))
        batch.add_column(sa.Column("reviewed_by", BigId, nullable=True))
        batch.add_column(sa.Column("reviewed_at", sa.DateTime(), nullable=True))
        batch.create_foreign_key("fk_company_documents_reviewed_by_users", "users", ["reviewed_by"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    with op.batch_alter_table("company_documents") as batch:
        batch.drop_constraint("fk_company_documents_reviewed_by_users", type_="foreignkey")
        batch.drop_column("reviewed_at")
        batch.drop_column("reviewed_by")
        batch.drop_column("review_note")
        batch.drop_column("review_status")
