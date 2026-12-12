"""Chatbot conversations.

Only adds the table ``chat_messages``. Existing data is not changed.

Revision ID: 0003_chatbot
Revises: 0002_egp_scraper
Create Date: 2026-11-23
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0003_chatbot"
down_revision = "0002_egp_scraper"
branch_labels = None
depends_on = None

BigId = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "chat_messages",
        sa.Column("id", BigId, primary_key=True, autoincrement=True),
        sa.Column("user_id", BigId, nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("intent", sa.String(48), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("reply", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_chat_messages"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_chat_messages_user_id_users", ondelete="CASCADE"),
    )
    op.create_index("ix_chat_messages_user_id_created_at", "chat_messages", ["user_id", "created_at"])


def downgrade() -> None:
    """Remove the chatbot table. Deletes stored conversations — development databases only."""
    op.drop_index("ix_chat_messages_user_id_created_at", table_name="chat_messages")
    op.drop_table("chat_messages")
