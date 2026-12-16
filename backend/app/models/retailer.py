"""Retailer registry model."""

from datetime import datetime
from enum import Enum

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RetailerStatus(str, Enum):
    WORKING = "working"
    LIMITED = "limited"
    SEARCH_LINK_ONLY = "search_link_only"
    TEMPORARILY_UNAVAILABLE = "temporarily_unavailable"
    NOT_CONFIGURED = "not_configured"


class RetailerRegion(str, Enum):
    AU = "AU"
    INTERNATIONAL = "international"
    MARKETPLACE = "marketplace"


class Retailer(Base):
    __tablename__ = "retailers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    website_url: Mapped[str] = mapped_column(String(512), nullable=False)
    region: Mapped[str] = mapped_column(String(32), nullable=False, default=RetailerRegion.AU.value)
    country_code: Mapped[str | None] = mapped_column(String(8), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="AUD")
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default=RetailerStatus.NOT_CONFIGURED.value, index=True
    )
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_marketplace: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    search_url_template: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    adapter_key: Mapped[str] = mapped_column(String(64), nullable=False, default="search_link")
    rate_limit_seconds: Mapped[float] = mapped_column(Float, nullable=False, default=2.0)
    robots_txt_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    product_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    offer_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    listings = relationship("RetailerListing", back_populates="retailer")
    jobs = relationship("CollectionJob", back_populates="retailer")
