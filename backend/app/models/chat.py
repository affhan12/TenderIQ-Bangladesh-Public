"""Chatbot conversations (one row per question and answer)."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, BigId


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (Index("ix_chat_messages_user_id_created_at", "user_id", "created_at"),)

    id: Mapped[int] = mapped_column(BigId, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigId, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    intent: Mapped[str] = mapped_column(String(48), nullable=False)
    #: Decision margin of the intent model (not a probability); NULL for empty input.
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    reply: Mapped[str] = mapped_column(Text, nullable=False)
    #: e-GP ID of the one tender this answer was about; a follow-up question without an ID uses it.
    context_tender: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)
