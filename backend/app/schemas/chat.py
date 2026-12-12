from __future__ import annotations

from pydantic import Field

from .common import CamelModel, IdStr, UtcDateTime
from .tender import TenderBrief


class ChatRequest(CamelModel):
    message: str = Field(min_length=1, max_length=500)


class ChatLink(CamelModel):
    label: str
    url: str


class ChatReplyOut(CamelModel):
    reply: str
    intent: str
    understood: bool
    #: LinearSVC decision margin of the intent model (not a probability); 1.0 when a cue rule decided.
    confidence: float | None = None
    tenders: list[TenderBrief] = []
    suggestions: list[str] = []
    link: ChatLink | None = None
    at: UtcDateTime


class ChatHistoryItem(CamelModel):
    id: IdStr
    message: str
    reply: str
    intent: str
    at: UtcDateTime


class ChatSuggestionsOut(CamelModel):
    suggestions: list[str]
    notice: str
