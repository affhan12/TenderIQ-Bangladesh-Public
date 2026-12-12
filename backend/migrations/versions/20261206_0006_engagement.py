"""Recommendations, new-tender alerts, e-mail digest and label audits.

Adds three columns to ``companies`` (new_tenders_seen_at, email_notifications, last_digest_at)
and two tables (notification_log, label_audits). Existing data is not changed.

Revision ID: 0006_engagement
Revises: 0005_bid_checklist
Create Date: 2026-12-06
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006_engagement"
down_revision = "0005_bid_checklist"
branch_labels = None
depends_on = None

BigId = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    with op.batch_alter_table("companies") as batch:
        batch.add_column(sa.Column("new_tenders_seen_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("email_notifications", sa.Boolean(), nullable=False, server_default=sa.true()))
        batch.add_column(sa.Column("last_digest_at", sa.DateTime(), nullable=True))
    op.create_table(
        "notification_log",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("company_id", BigId, nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("tender_id", BigId, nullable=False),
        sa.Column("sent_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"], name="fk_notification_log_company_id_companies", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["tender_id"], ["tenders.id"], name="fk_notification_log_tender_id_tenders", ondelete="CASCADE"),
        sa.UniqueConstraint("company_id", "kind", "tender_id", name="uq_notification_log_company_id_kind_tender_id"),
    )
    op.create_table(
        "label_audits",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("tender_id", BigId, nullable=False),
        sa.Column("domains", sa.JSON(), nullable=False),
        sa.Column("system_domains", sa.JSON(), nullable=False),
        sa.Column("system_source", sa.String(16), nullable=False),
        sa.Column("created_by", BigId, nullable=True),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["tender_id"], ["tenders.id"], name="fk_label_audits_tender_id_tenders", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_label_audits_created_by_users", ondelete="SET NULL"),
        sa.UniqueConstraint("tender_id", name="uq_label_audits_tender_id"),
    )

def downgrade() -> None:
    op.drop_table("label_audits")
    op.drop_table("notification_log")
    with op.batch_alter_table("companies") as batch:
        batch.drop_column("last_digest_at")
        batch.drop_column("email_notifications")
        batch.drop_column("new_tenders_seen_at")
