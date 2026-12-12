"""Bid preparation checklist on tracked tenders.

Adds one nullable JSON column ``tracked_tenders.checklist`` (keys of the manual steps the
company has ticked). Existing rows keep NULL = nothing ticked.

Revision ID: 0005_bid_checklist
Revises: 0004_contract_awards
Create Date: 2026-12-06
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0005_bid_checklist"
down_revision = "0004_contract_awards"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("tracked_tenders") as batch:
        batch.add_column(sa.Column("checklist", sa.JSON(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("tracked_tenders") as batch:
        batch.drop_column("checklist")
