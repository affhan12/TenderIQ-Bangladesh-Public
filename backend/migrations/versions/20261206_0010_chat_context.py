"""Chat follow-up context: remember the tender an answer was about.

Adds the nullable column ``chat_messages.context_tender``.

Revision ID: 0010_chat_context
Revises: 0009_document_review
Create Date: 2026-12-06
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0010_chat_context"
down_revision = "0009_document_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("chat_messages") as batch:
        batch.add_column(sa.Column("context_tender", sa.String(16), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("chat_messages") as batch:
        batch.drop_column("context_tender")
