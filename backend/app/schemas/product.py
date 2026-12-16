"""Product and search schemas."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import APIModel


class ListingOffer(APIModel):
    id: int
    retailer_id: int
    retailer_slug: str
    retailer_name: str
    retailer_region: str
    is_marketplace: bool = False
    title: str
    brand: str | None = None
    model: str | None = None
    size: str | None = None
    colour: str | None = None
    condition: str = "new"
    currency: str
    price: Decimal | None = None
    price_aud: Decimal | None = None
    original_price: Decimal | None = None
    shipping_cost_aud: Decimal | None = None
    import_charges_aud: Decimal | None = None
    total_delivered_aud: Decimal | None = None
    shipping_known: bool = False
    shipping_estimated: bool = False
    shipping_note: str | None = None
    delivered_price_available: bool = False
    ship_to: str = "Australia (mainland)"
    in_stock: bool | None = None
    is_clearance: bool = False
    is_stale: bool = False
    product_url: str
    is_affiliate: bool = False
    image_url: str | None = None
    seller_name: str | None = None
    location: str | None = None
    last_checked_at: datetime | None = None
    discount_percent: float | None = None


class ProductVariantSummary(APIModel):
    id: int
    size: str | None = None
    colour: str | None = None
    condition: str = "new"
    image_url: str | None = None
    offer_count: int = 0
    cheapest_price_aud: Decimal | None = None
    cheapest_delivered_aud: Decimal | None = None
    delivered_price_available: bool = False


class ProductSearchResult(APIModel):
    id: int
    brand: str | None = None
    name: str
    model: str | None = None
    category: str | None = None
    image_url: str | None = None
    condition: str = "new"
    size: str | None = None
    colour: str | None = None
    variant_id: int | None = None
    offer_count: int = 0
    retailer_count: int = 0
    cheapest_price_aud: Decimal | None = None
    cheapest_delivered_aud: Decimal | None = None
    delivered_price_available: bool = False
    delivered_is_estimated: bool = False
    in_stock: bool | None = None
    is_clearance: bool = False
    last_checked_at: datetime | None = None
    is_stale: bool = False
    score: float | None = None


class ProductDetail(APIModel):
    id: int
    brand: str | None = None
    name: str
    model: str | None = None
    category: str | None = None
    description: str | None = None
    image_url: str | None = None
    gtin: str | None = None
    mpn: str | None = None
    variants: list[ProductVariantSummary] = Field(default_factory=list)
    offers: list[ListingOffer] = Field(default_factory=list)
    marketplace_offers: list[ListingOffer] = Field(default_factory=list)
    cheapest_delivered: ListingOffer | None = None
    cheapest_australian: ListingOffer | None = None
    cheapest_international: ListingOffer | None = None
    search_links: list[dict] = Field(default_factory=list)
    safety_warning: str | None = None
    affiliate_disclosure: str | None = None


class SearchFilters(BaseModel):
    q: str = ""
    brand: str | None = None
    category: str | None = None
    size: str | None = None
    colour: str | None = None
    condition: str | None = None
    retailer: str | None = None
    region: str | None = None  # AU | international | marketplace
    in_stock: bool | None = None
    clearance: bool | None = None
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    sort: str = "lowest_delivered"
    page: int = 1
    page_size: int = 24


class DealResult(ProductSearchResult):
    discount_percent: float | None = None
    previous_price_aud: Decimal | None = None


class PriceHistoryPoint(APIModel):
    recorded_at: datetime
    price_aud: Decimal | None = None
    total_delivered_aud: Decimal | None = None
    in_stock: bool | None = None
    retailer_slug: str | None = None


class PriceHistoryResponse(APIModel):
    variant_id: int | None = None
    listing_id: int | None = None
    range: str
    lowest: Decimal | None = None
    highest: Decimal | None = None
    current: Decimal | None = None
    points: list[PriceHistoryPoint] = Field(default_factory=list)
