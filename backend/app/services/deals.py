"""Best deals detection from verified price history / retailer reference prices."""

from __future__ import annotations

import math
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.listing import PriceHistory, RetailerListing
from app.models.product import Product, ProductVariant
from app.models.retailer import Retailer
from app.schemas.common import PaginatedResponse
from app.schemas.product import DealResult
from app.services.pricing import discount_percent


def get_deals(
    db: Session,
    *,
    category: str | None = None,
    brand: str | None = None,
    retailer: str | None = None,
    condition: str | None = None,
    min_discount: float | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    page: int = 1,
    page_size: int = 24,
) -> PaginatedResponse[DealResult]:
    stmt = (
        select(Product, ProductVariant, RetailerListing, Retailer)
        .join(ProductVariant, ProductVariant.product_id == Product.id)
        .join(RetailerListing, RetailerListing.variant_id == ProductVariant.id)
        .join(Retailer, Retailer.id == RetailerListing.retailer_id)
        .where(Retailer.enabled.is_(True))
        .where(RetailerListing.price_aud.is_not(None))
    )
    if category:
        stmt = stmt.where(Product.category.ilike(category))
    if brand:
        stmt = stmt.where(Product.brand.ilike(brand))
    if retailer:
        stmt = stmt.where(Retailer.slug == retailer)
    if condition:
        stmt = stmt.where(ProductVariant.condition == condition)
    if min_price is not None:
        stmt = stmt.where(RetailerListing.price_aud >= min_price)
    if max_price is not None:
        stmt = stmt.where(RetailerListing.price_aud <= max_price)

    rows = db.execute(stmt).all()
    deals: list[DealResult] = []

    for product, variant, listing, _retailer in rows:
        disc = discount_percent(listing.price, listing.original_price)
        previous = None

        # Historical high vs current for verified reductions
        history = db.scalars(
            select(PriceHistory)
            .where(PriceHistory.listing_id == listing.id)
            .order_by(PriceHistory.recorded_at.desc())
            .limit(30)
        ).all()
        if history:
            aud_prices = [h.price_aud for h in history if h.price_aud is not None]
            if aud_prices and listing.price_aud is not None:
                highest = max(aud_prices)
                if highest > listing.price_aud:
                    hist_disc = float(
                        ((highest - listing.price_aud) / highest * 100).quantize(Decimal("0.1"))
                    )
                    if disc is None or hist_disc > disc:
                        disc = hist_disc
                        previous = highest

        if listing.original_price is not None and listing.price is not None:
            previous = previous or listing.original_price

        is_deal = listing.is_clearance or (disc is not None and disc >= (min_discount or 5))
        if min_discount is not None and (disc is None or disc < min_discount):
            continue
        if not is_deal and min_discount is None:
            # Default deals page: clearance OR any verified discount
            if not listing.is_clearance and disc is None:
                continue

        deals.append(
            DealResult(
                id=product.id,
                brand=product.brand,
                name=product.name,
                model=product.model,
                category=product.category,
                image_url=listing.image_url or variant.image_url or product.image_url,
                condition=variant.condition,
                size=variant.size,
                colour=variant.colour,
                variant_id=variant.id,
                offer_count=1,
                retailer_count=1,
                cheapest_price_aud=listing.price_aud,
                cheapest_delivered_aud=listing.total_delivered_aud,
                delivered_price_available=listing.total_delivered_aud is not None,
                delivered_is_estimated=bool(getattr(listing, "shipping_estimated", False)),
                in_stock=listing.in_stock,
                is_clearance=listing.is_clearance,
                last_checked_at=listing.last_checked_at,
                is_stale=listing.is_stale,
                discount_percent=disc,
                previous_price_aud=previous if isinstance(previous, Decimal) else (
                    Decimal(str(previous)) if previous is not None else None
                ),
            )
        )

    deals.sort(key=lambda d: (-(d.discount_percent or 0), d.cheapest_price_aud or Decimal("999999")))
    total = len(deals)
    pages = max(1, math.ceil(total / page_size)) if total else 0
    start = (page - 1) * page_size
    return PaginatedResponse(
        items=deals[start : start + page_size],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )
