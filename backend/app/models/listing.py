"""Retailer listing and price history models."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RetailerListing(Base):
    __tablename__ = "retailer_listings"
    __table_args__ = (
        UniqueConstraint("retailer_id", "external_id", name="uq_retailer_external_id"),
        UniqueConstraint("retailer_id", "product_url", name="uq_retailer_product_url"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    retailer_id: Mapped[int] = mapped_column(
        ForeignKey("retailers.id", ondelete="CASCADE"), index=True
    )
    variant_id: Mapped[int | None] = mapped_column(
        ForeignKey("product_variants.id", ondelete="SET NULL"), nullable=True, index=True
    )
    external_id: Mapped[str | None] = mapped_column(String(256), nullable=True)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    brand: Mapped[str | None] = mapped_column(String(128), nullable=True)
    model: Mapped[str | None] = mapped_column(String(256), nullable=True)
    category: Mapped[str | None] = mapped_column(String(128), nullable=True)
    size: Mapped[str | None] = mapped_column(String(64), nullable=True)
    colour: Mapped[str | None] = mapped_column(String(128), nullable=True)
    condition: Mapped[str] = mapped_column(String(32), nullable=False, default="new")
    sku: Mapped[str | None] = mapped_column(String(128), nullable=True)
    gtin: Mapped[str | None] = mapped_column(String(32), nullable=True)
    mpn: Mapped[str | None] = mapped_column(String(64), nullable=True)
    product_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    image_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="AUD")
    price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    original_price: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    price_aud: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    shipping_cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    shipping_cost_aud: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    import_charges_aud: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    total_delivered_aud: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    shipping_known: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    shipping_estimated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    shipping_note: Mapped[str | None] = mapped_column(String(256), nullable=True)
    in_stock: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    is_clearance: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    seller_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    location: Mapped[str | None] = mapped_column(String(256), nullable=True)
    listing_age_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    raw_payload: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    retailer = relationship("Retailer", back_populates="listings")
    variant = relationship("ProductVariant", back_populates="listings")
    price_history = relationship(
        "PriceHistory", back_populates="listing", cascade="all, delete-orphan"
    )


class PriceHistory(Base):
    __tablename__ = "price_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    listing_id: Mapped[int] = mapped_column(
        ForeignKey("retailer_listings.id", ondelete="CASCADE"), index=True
    )
    variant_id: Mapped[int | None] = mapped_column(
        ForeignKey("product_variants.id", ondelete="SET NULL"), nullable=True, index=True
    )
    retailer_id: Mapped[int] = mapped_column(
        ForeignKey("retailers.id", ondelete="CASCADE"), index=True
    )
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    price_aud: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    shipping_cost_aud: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    total_delivered_aud: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    in_stock: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    listing = relationship("RetailerListing", back_populates="price_history")
