"""Contract awards (e-GP eContracts list).

Only adds the table ``contract_awards``. Existing data is not changed.

Revision ID: 0004_contract_awards
Revises: 0003_chatbot
Create Date: 2026-12-06
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004_contract_awards"
down_revision = "0003_chatbot"
branch_labels = None
depends_on = None

BigId = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "contract_awards",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("row_hash", sa.String(64), nullable=False),
        sa.Column("egp_tender_id", sa.String(16), nullable=False),
        sa.Column("title", sa.String(1000), nullable=False),
        sa.Column("ministry", sa.String(500), nullable=False),
        sa.Column("procuring_entity", sa.String(500), nullable=False),
        sa.Column("procurement_method", sa.String(32), nullable=False),
        sa.Column("district", sa.String(64), nullable=False),
        sa.Column("signing_date", sa.Date(), nullable=True),
        sa.Column("awarded_to", sa.String(500), nullable=False),
        sa.Column("winner_key", sa.String(255), nullable=False),
        sa.Column("value_bdt", sa.Float(), nullable=True),
        sa.Column("domains", sa.String(255), nullable=False),
        sa.Column("source_file", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_contract_awards"),
        sa.UniqueConstraint("row_hash", name="uq_contract_awards_row_hash"),
    )
    op.create_index("ix_contract_awards_egp_tender_id", "contract_awards", ["egp_tender_id"])
    op.create_index("ix_contract_awards_winner_key", "contract_awards", ["winner_key"])
    op.create_index("ix_contract_awards_signing_date", "contract_awards", ["signing_date"])


def downgrade() -> None:
    """Remove the award table. Imported awards can be imported again from the CSV."""
    op.drop_index("ix_contract_awards_signing_date", table_name="contract_awards")
    op.drop_index("ix_contract_awards_winner_key", table_name="contract_awards")
    op.drop_index("ix_contract_awards_egp_tender_id", table_name="contract_awards")
    op.drop_table("contract_awards")
