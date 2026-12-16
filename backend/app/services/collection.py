"""Persist collected offers into listings, match products, record history."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.collection import CollectionJob, CollectionLog
from app.models.listing import PriceHistory, RetailerListing
from app.models.retailer import Retailer
from app.retailers.base import CollectedOffer, CollectionResult
from app.retailers.registry import get_adapter
from app.services.currency import ensure_rates
from app.services.matching import find_best_match, queue_match_review
from app.services.pricing import recalculate_listing_prices
from app.services.search import index_product, rebuild_fts

logger = logging.getLogger(__name__)


def _log(db: Session, job: CollectionJob, message: str, level: str = "info") -> None:
    db.add(CollectionLog(job_id=job.id, level=level, message=message))
    db.commit()


def run_collection_job(
    db: Session,
    job_id: int,
    max_items: int = 30,
) -> CollectionJob:
    job = db.get(CollectionJob, job_id)
    if not job:
        raise ValueError(f"Job {job_id} not found")

    # Prevent duplicate running jobs for same retailer
    if job.retailer_id:
        running = db.scalar(
            select(CollectionJob).where(
                CollectionJob.retailer_id == job.retailer_id,
                CollectionJob.status == "running",
                CollectionJob.id != job.id,
            )
        )
        if running:
            job.status = "failed"
            job.error_message = f"Another job ({running.id}) is already running for this retailer."
            job.finished_at = datetime.now(timezone.utc)
            db.commit()
            return job

    job.status = "running"
    job.started_at = datetime.now(timezone.utc)
    job.progress_current = 0
    job.progress_total = max_items
    db.commit()
    _log(db, job, "Collection started")

    retailer: Retailer | None = db.get(Retailer, job.retailer_id) if job.retailer_id else None
    if retailer is None:
        job.status = "failed"
        job.error_message = "Retailer not found"
        job.finished_at = datetime.now(timezone.utc)
        db.commit()
        return job

    if not retailer.enabled:
        job.status = "failed"
        job.error_message = "Retailer is disabled"
        job.finished_at = datetime.now(timezone.utc)
        db.commit()
        return job

    try:
        ensure_rates(db)
        adapter = get_adapter(retailer)
        _log(db, job, f"Using adapter '{adapter.key}' for {retailer.name}")
        result: CollectionResult = adapter.collect(query=job.query, max_items=max_items)
        _log(db, job, result.message or "Adapter finished")
        collected = persist_collection_result(db, retailer, result)
        job.progress_current = collected
        job.progress_total = max(collected, 1)
        job.items_collected = collected
        job.status = "completed"
        job.finished_at = datetime.now(timezone.utc)
        db.commit()
        _log(db, job, f"Completed with {collected} offers. Retailer status={retailer.status}")
        rebuild_fts(db)
        return job

    except Exception as exc:  # noqa: BLE001
        logger.exception("Collection job %s failed", job_id)
        db.rollback()
        job = db.get(CollectionJob, job_id)
        retailer = db.get(Retailer, job.retailer_id) if job and job.retailer_id else None
        if job:
            job.status = "failed"
            job.error_message = str(exc)
            job.finished_at = datetime.now(timezone.utc)
            db.commit()
            _log(db, job, f"Failed: {exc}", level="error")
        if retailer:
            retailer.last_error_at = datetime.now(timezone.utc)
            retailer.last_error_message = str(exc)
            retailer.status = "temporarily_unavailable"
            db.commit()
        return job  # type: ignore[return-value]


def persist_collection_result(
    db: Session,
    retailer: Retailer,
    result: CollectionResult,
) -> int:
    """Persist offers from an adapter result and update retailer status/counts."""
    if result.status in {
        "working",
        "limited",
        "search_link_only",
        "temporarily_unavailable",
        "not_configured",
    }:
        if result.status == "working" and not result.offers:
            retailer.status = "limited"
        else:
            retailer.status = result.status

    collected = 0
    for offer in result.offers:
        listing = _upsert_offer(db, retailer, offer)
        match = find_best_match(db, listing)
        if match.needs_review:
            from app.models.product import Product
            from app.services.matching import _get_or_create_variant
            from app.services.normalise import infer_category, normalise_brand, normalise_name

            product = Product(
                brand=normalise_brand(listing.brand),
                name=listing.title,
                model=listing.model,
                category=listing.category or infer_category(listing.title),
                normalised_name=normalise_name(listing.title),
                image_url=listing.image_url,
                gtin=listing.gtin,
                mpn=listing.mpn,
            )
            db.add(product)
            db.flush()
            variant = _get_or_create_variant(db, product, listing)
            listing.variant_id = variant.id
            queue_match_review(
                db,
                listing,
                match.confidence,
                match.rationale,
                candidate_product_id=None,
            )
            index_product(db, product)
        elif match.product and match.variant:
            listing.variant_id = match.variant.id
            if listing.image_url and not match.product.image_url:
                match.product.image_url = listing.image_url
            index_product(db, match.product)

        recalculate_listing_prices(db, listing, retailer=retailer)
        _record_history(db, listing)
        collected += 1
        db.commit()

    from sqlalchemy import func as sa_func

    retailer.offer_count = (
        db.scalar(
            select(sa_func.count())
            .select_from(RetailerListing)
            .where(RetailerListing.retailer_id == retailer.id)
        )
        or 0
    )
    retailer.product_count = (
        db.scalar(
            select(sa_func.count(sa_func.distinct(RetailerListing.variant_id))).where(
                RetailerListing.retailer_id == retailer.id,
                RetailerListing.variant_id.is_not(None),
            )
        )
        or 0
    )

    if result.offers:
        retailer.last_success_at = datetime.now(timezone.utc)
        retailer.last_error_message = None
    elif result.status == "temporarily_unavailable":
        retailer.last_error_at = datetime.now(timezone.utc)
        retailer.last_error_message = result.message

    db.commit()
    return collected


def _upsert_offer(db: Session, retailer: Retailer, offer: CollectedOffer) -> RetailerListing:
    listing = None
    if offer.external_id:
        listing = db.scalar(
            select(RetailerListing).where(
                RetailerListing.retailer_id == retailer.id,
                RetailerListing.external_id == offer.external_id,
            )
        )
    if listing is None:
        listing = db.scalar(
            select(RetailerListing).where(
                RetailerListing.retailer_id == retailer.id,
                RetailerListing.product_url == offer.product_url,
            )
        )
    if listing is None:
        listing = RetailerListing(
            retailer_id=retailer.id,
            external_id=offer.external_id,
            title=offer.title,
            product_url=offer.product_url,
            currency=offer.currency,
        )
        db.add(listing)

    listing.external_id = offer.external_id
    listing.title = offer.title
    listing.brand = offer.brand
    listing.model = offer.model
    listing.category = offer.category
    listing.size = offer.size
    listing.colour = offer.colour
    listing.condition = offer.condition
    listing.sku = offer.sku
    listing.gtin = offer.gtin
    listing.mpn = offer.mpn
    listing.product_url = offer.product_url
    listing.image_url = offer.image_url
    listing.currency = offer.currency
    listing.price = offer.price
    listing.original_price = offer.original_price
    listing.shipping_cost = offer.shipping_cost
    listing.shipping_known = offer.shipping_known
    # Reset so pricing can re-apply AU policy when the scrape has no freight.
    listing.shipping_estimated = False
    listing.shipping_note = None
    listing.import_charges_aud = offer.import_charges_aud
    listing.in_stock = offer.in_stock
    listing.is_clearance = offer.is_clearance
    listing.seller_name = offer.seller_name
    listing.location = offer.location
    listing.listing_age_days = offer.listing_age_days
    listing.last_checked_at = offer.checked_at
    listing.raw_payload = json.dumps(offer.raw)[:5000] if offer.raw else None
    db.flush()
    return listing


def _record_history(db: Session, listing: RetailerListing) -> None:
    if listing.price is None:
        return
    db.add(
        PriceHistory(
            listing_id=listing.id,
            variant_id=listing.variant_id,
            retailer_id=listing.retailer_id,
            price=listing.price,
            currency=listing.currency,
            price_aud=listing.price_aud,
            shipping_cost_aud=listing.shipping_cost_aud,
            total_delivered_aud=listing.total_delivered_aud,
            in_stock=listing.in_stock,
            recorded_at=datetime.now(timezone.utc),
        )
    )
