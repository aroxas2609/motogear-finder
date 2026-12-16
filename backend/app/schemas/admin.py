"""Admin and retailer schemas."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.common import APIModel


class RetailerOut(APIModel):
    id: int
    slug: str
    name: str
    website_url: str
    region: str
    country_code: str | None = None
    currency: str
    status: str
    enabled: bool
    is_marketplace: bool
    search_url_template: str | None = None
    adapter_key: str
    rate_limit_seconds: float
    robots_txt_notes: str | None = None
    status_notes: str | None = None
    last_success_at: datetime | None = None
    last_error_at: datetime | None = None
    last_error_message: str | None = None
    product_count: int
    offer_count: int


class RetailerUpdate(BaseModel):
    enabled: bool | None = None
    rate_limit_seconds: float | None = None
    schedule_cron: str | None = None
    status_notes: str | None = None


class AdminLogin(BaseModel):
    username: str
    password: str


class AdminToken(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CollectionJobOut(APIModel):
    id: int
    retailer_id: int | None
    retailer_name: str | None = None
    job_type: str
    status: str
    query: str | None = None
    progress_current: int
    progress_total: int
    items_collected: int
    error_message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime


class CollectionLogOut(APIModel):
    id: int
    level: str
    message: str
    created_at: datetime


class StartCollectionRequest(BaseModel):
    retailer_slug: str | None = None
    query: str | None = None
    job_type: str = "collect"
    max_items: int = Field(default=30, ge=1, le=200)


class AdminDashboard(BaseModel):
    retailers: list[RetailerOut]
    recent_jobs: list[CollectionJobOut]
    totals: dict
    exchange_rates: list[dict]


class MatchReviewOut(APIModel):
    id: int
    source_listing_id: int
    candidate_product_id: int | None
    confidence: float
    status: str
    rationale: str | None = None
    created_at: datetime


class MatchReviewDecision(BaseModel):
    decision: str  # approve | reject
    merge_into_product_id: int | None = None


class SavedProductCreate(BaseModel):
    client_key: str
    product_id: int | None = None
    variant_id: int | None = None
    notes: str | None = None


class SavedProductOut(APIModel):
    id: int
    client_key: str
    product_id: int | None
    variant_id: int | None
    notes: str | None
    created_at: datetime
    product_name: str | None = None
    brand: str | None = None
    image_url: str | None = None
    cheapest_price_aud: Decimal | None = None


class PriceAlertCreate(BaseModel):
    client_key: str
    product_id: int | None = None
    variant_id: int | None = None
    target_price_aud: Decimal
    use_delivered_price: bool = True
    label: str | None = None


class PriceAlertOut(APIModel):
    id: int
    client_key: str
    product_id: int | None
    variant_id: int | None
    target_price_aud: Decimal
    use_delivered_price: bool
    active: bool
    triggered: bool
    triggered_at: datetime | None
    label: str | None
    created_at: datetime
    product_name: str | None = None
    current_price_aud: Decimal | None = None


class RefreshPricesRequest(BaseModel):
    product_id: int | None = None
    query: str | None = None
    retailer_slugs: list[str] | None = None


class ExchangeRateOut(APIModel):
    base_currency: str
    quote_currency: str
    rate: Decimal
    source: str
    rate_date: str | None
    fetched_at: datetime
    is_stale: bool
