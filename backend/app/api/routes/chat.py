from __future__ import annotations

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbDep
from app.schemas.chat import ChatHistoryItem, ChatReplyOut, ChatRequest, ChatSuggestionsOut
from app.services import chat_service

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.post("", response_model=ChatReplyOut)
def ask(body: ChatRequest, user: CurrentUser, db: DbDep) -> ChatReplyOut:
    """Answer one chat message (company users and administrators). The exchange is stored in chat_messages."""
    return chat_service.answer(db, user, body.message)


@router.get("/suggestions", response_model=ChatSuggestionsOut)
def suggestions(user: CurrentUser) -> ChatSuggestionsOut:
    return chat_service.suggestions(user)


@router.get("/history", response_model=list[ChatHistoryItem])
def history(user: CurrentUser, db: DbDep, limit: int = Query(default=30, ge=1, le=100)) -> list[ChatHistoryItem]:
    """The signed-in user's own recent exchanges, oldest first."""
    return chat_service.history(db, user, limit)
