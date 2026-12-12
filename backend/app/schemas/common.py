"""Shared schema base: camelCase JSON for the React frontend, snake_case in Python."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, PlainSerializer
from pydantic.alias_generators import to_camel

from app.domain.dates import to_iso_utc


class CamelModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


#: Naive-UTC datetimes serialised as ISO 8601 with "Z".
UtcDateTime = Annotated[datetime, PlainSerializer(lambda v: to_iso_utc(v), return_type=str)]
#: Database integer ids are exposed as strings (the frontend treats ids as opaque strings).
IdStr = Annotated[int, PlainSerializer(lambda v: str(v), return_type=str)]

T = TypeVar("T")


class Paginated(CamelModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class Message(CamelModel):
    detail: str


class ActivityOut(CamelModel):
    id: IdStr
    kind: str
    message: str
    at: UtcDateTime
