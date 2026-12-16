"""Retailer adapter interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any


@dataclass
class CollectedOffer:
    external_id: str | None
    title: str
    product_url: str
    currency: str
    price: Decimal | None
    brand: str | None = None
    model: str | None = None
    category: str | None = None
    size: str | None = None
    colour: str | None = None
    condition: str = "new"
    sku: str | None = None
    gtin: str | None = None
    mpn: str | None = None
    image_url: str | None = None
    original_price: Decimal | None = None
    shipping_cost: Decimal | None = None
    shipping_known: bool = False
    import_charges_aud: Decimal | None = None
    in_stock: bool | None = None
    is_clearance: bool = False
    seller_name: str | None = None
    location: str | None = None
    listing_age_days: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)
    checked_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class CollectionResult:
    offers: list[CollectedOffer]
    status: str  # working | limited | search_link_only | temporarily_unavailable
    message: str = ""
    search_url: str | None = None


class RetailerAdapter(ABC):
    key: str = "base"
    name: str = "Base"
    supports_live_search: bool = False
    supports_collection: bool = False

    @abstractmethod
    def build_search_url(self, query: str) -> str:
        raise NotImplementedError

    def collect(self, query: str | None = None, max_items: int = 30) -> CollectionResult:
        """Default: search-link only."""
        q = query or "motorcycle helmet"
        return CollectionResult(
            offers=[],
            status="search_link_only",
            message="Automated collection is not configured for this retailer.",
            search_url=self.build_search_url(q),
        )

    def refresh_url(self, product_url: str) -> CollectedOffer | None:
        return None
