"""Company self-review of extracted requirements and review requests.

Adds ``tender_matches.basis`` (admin / self; existing rows: admin) and two tables
(company_req_reviews, review_requests). Existing data is not changed.

Revision ID: 0007_self_review
Revises: 0006_engagement
Create Date: 2026-12-06
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0007_self_review"
down_revision = "0006_engagement"
branch_labels = None
depends_on = None

BigId = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    with op.batch_alter_table("tender_matches") as batch:
        batch.add_column(sa.Column("basis", sa.String(16), nullable=False, server_default="admin"))
    op.create_table(
        "company_req_reviews",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("company_id", BigId, nullable=False),
        sa.Column("requirement_id", BigId, nullable=False),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("value_num", sa.Numeric(18, 2), nullable=True),
        sa.Column("updated_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_company_req_reviews_company_id_companies", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requirement_id"], ["tender_requirements.id"], name="fk_company_req_reviews_requirement_id_tender_requirements", ondelete="CASCADE"),
        sa.UniqueConstraint("company_id", "requirement_id", name="uq_company_req_reviews_company_id_requirement_id"),
    )
    op.create_table(
        "review_requests",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("company_id", BigId, nullable=False),
        sa.Column("tender_id", BigId, nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_review_requests_company_id_companies", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tender_id"], ["tenders.id"], name="fk_review_requests_tender_id_tenders", ondelete="CASCADE"),
        sa.UniqueConstraint("company_id", "tender_id", name="uq_review_requests_company_id_tender_id"),
    )


def downgrade() -> None:
    op.drop_table("review_requests")
    op.drop_table("company_req_reviews")
    with op.batch_alter_table("tender_matches") as batch:
        batch.drop_column("basis")
