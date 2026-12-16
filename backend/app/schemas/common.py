"""Shared response schemas."""

from datetime import datetime
from decimal import Decimal
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class APIModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    pages: int


class MessageResponse(BaseModel):
    message: str
    detail: Any | None = None


class Money(BaseModel):
    amount: Decimal | None = None
    currency: str = "AUD"
    display: str | None = None


class Timestamped(BaseModel):
    created_at: datetime | None = None
    updated_at: datetime | None = None


class SearchLink(APIModel):
    retailer_slug: str
    retailer_name: str
    region: str
    status: str
    url: str
    verified: bool = False
    note: str = "Opens retailer search. Prices are not verified by MotoGear Finder."
