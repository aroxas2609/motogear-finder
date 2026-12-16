"""Price normalisation and delivered-price calculation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy.orm import Session

from app.models.listing import RetailerListing
from app.models.retailer import Retailer
from app.services.currency import convert_to_aud
from app.services.shipping import estimate_au_shipping


STALE_AFTER_DAYS = 14


def recalculate_listing_prices(
    db: Session,
    listing: RetailerListing,
    retailer: Retailer | None = None,
) -> RetailerListing:
    price_aud, _ = convert_to_aud(db, listing.price, listing.currency)
    listing.price_aud = price_aud

    if retailer is None and listing.retailer_id:
        retailer = db.get(Retailer, listing.retailer_id)

    # Scraped shipping wins. Policy estimates apply for AU domestic only.
    use_scraped = (
        listing.shipping_cost is not None
        and listing.shipping_known
        and not bool(getattr(listing, "shipping_estimated", False))
    )

    if use_scraped:
        shipping_aud, _ = convert_to_aud(db, listing.shipping_cost, listing.currency)
        listing.shipping_cost_aud = shipping_aud
        listing.shipping_known = True
        listing.shipping_estimated = False
        listing.shipping_note = "Shipping from retailer listing"
    else:
        estimate = estimate_au_shipping(retailer, listing.price_aud) if retailer else None
        if estimate is not None:
            listing.shipping_cost = estimate.amount_aud
            listing.shipping_cost_aud = estimate.amount_aud
            listing.shipping_known = True
            listing.shipping_estimated = True
            listing.shipping_note = estimate.note
        else:
            listing.shipping_cost = None
            listing.shipping_cost_aud = None
            listing.shipping_known = False
            listing.shipping_estimated = False
            listing.shipping_note = None

    if listing.import_charges_aud is None:
        # Never invent import charges
        pass

    if (
        listing.shipping_known
        and listing.price_aud is not None
        and listing.shipping_cost_aud is not None
    ):
        import_charges = listing.import_charges_aud or Decimal("0")
        listing.total_delivered_aud = (
            listing.price_aud + listing.shipping_cost_aud + import_charges
        ).quantize(Decimal("0.01"))
    else:
        listing.total_delivered_aud = None

    listing.is_stale = _is_stale(listing.last_checked_at)
    return listing


def backfill_delivered_prices(db: Session, *, limit: int = 8000) -> int:
    """Recompute delivered totals (AU estimates) for existing listings."""
    from sqlalchemy import select

    updated = 0
    listings = list(
        db.scalars(
            select(RetailerListing).where(RetailerListing.price.is_not(None)).limit(limit)
        ).all()
    )
    for listing in listings:
        before = listing.total_delivered_aud
        # Force re-estimate path for rows that never had scraped shipping.
        if not listing.shipping_known or listing.shipping_estimated:
            listing.shipping_estimated = True  # ensure policy path re-runs
        recalculate_listing_prices(db, listing)
        if listing.total_delivered_aud != before:
            updated += 1
    db.commit()
    return updated


def _is_stale(checked_at: datetime | None) -> bool:
    if checked_at is None:
        return True
    if checked_at.tzinfo is None:
        checked_at = checked_at.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) - checked_at > timedelta(days=STALE_AFTER_DAYS)


def discount_percent(price: Decimal | None, original: Decimal | None) -> float | None:
    if price is None or original is None or original <= 0 or price >= original:
        return None
    return float(((original - price) / original * 100).quantize(Decimal("0.1")))


def format_aud(amount: Decimal | None) -> str | None:
    if amount is None:
        return None
    return f"${amount:,.2f} AUD"
