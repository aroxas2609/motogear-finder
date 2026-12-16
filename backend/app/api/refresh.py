"""Live price refresh via background jobs."""

from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.models.collection import CollectionJob
from app.models.listing import RetailerListing
from app.models.product import Product, ProductVariant
from app.models.retailer import Retailer
from app.retailers.registry import get_adapter
from app.schemas.admin import CollectionJobOut, RefreshPricesRequest
from app.services.collection import _record_history, run_collection_job
from app.services.pricing import recalculate_listing_prices
from app.services.currency import ensure_rates

router = APIRouter(prefix="/refresh", tags=["refresh"])


def _run_job(job_id: int, max_items: int) -> None:
    db = SessionLocal()
    try:
        run_collection_job(db, job_id, max_items=max_items)
    finally:
        db.close()


@router.post("/prices", response_model=CollectionJobOut)
def refresh_prices(
    payload: RefreshPricesRequest,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Start a non-blocking refresh. Prefer product listing URL refresh when possible."""
    ensure_rates(db)

    # If product_id provided, try refreshing known listing URLs for working adapters
    if payload.product_id:
        listings = db.execute(
            select(RetailerListing, Retailer)
            .join(Retailer, Retailer.id == RetailerListing.retailer_id)
            .join(ProductVariant, ProductVariant.id == RetailerListing.variant_id)
            .where(ProductVariant.product_id == payload.product_id)
            .where(Retailer.enabled.is_(True))
        ).all()

        updated = 0
        for listing, retailer in listings:
            if payload.retailer_slugs and retailer.slug not in payload.retailer_slugs:
                continue
            adapter = get_adapter(retailer)
            offer = adapter.refresh_url(listing.product_url)
            if offer and offer.price is not None:
                listing.price = offer.price
                listing.currency = offer.currency
                listing.in_stock = offer.in_stock
                listing.last_checked_at = datetime.now(timezone.utc)
                listing.title = offer.title or listing.title
                listing.image_url = offer.image_url or listing.image_url
                recalculate_listing_prices(db, listing)
                _record_history(db, listing)
                updated += 1
        db.commit()

        job = CollectionJob(
            retailer_id=None,
            job_type="refresh",
            status="completed",
            query=payload.query or f"product:{payload.product_id}",
            progress_current=updated,
            progress_total=len(listings),
            items_collected=updated,
            started_at=datetime.now(timezone.utc),
            finished_at=datetime.now(timezone.utc),
        )
        db.add(job)
        db.commit()
        db.refresh(job)
        return CollectionJobOut(
            id=job.id,
            retailer_id=None,
            retailer_name=None,
            job_type=job.job_type,
            status=job.status,
            query=job.query,
            progress_current=job.progress_current,
            progress_total=job.progress_total,
            items_collected=job.items_collected,
            error_message=job.error_message,
            started_at=job.started_at,
            finished_at=job.finished_at,
            created_at=job.created_at,
        )

    # Otherwise start a collection job for a retailer that supports it
    slug = (payload.retailer_slugs or ["sportsbikeshop"])[0]
    retailer = db.scalar(select(Retailer).where(Retailer.slug == slug))
    if not retailer:
        raise HTTPException(status_code=404, detail="Retailer not found")

    job = CollectionJob(
        retailer_id=retailer.id,
        job_type="refresh",
        status="pending",
        query=payload.query,
        progress_current=0,
        progress_total=0,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    background.add_task(_run_job, job.id, 20)
    return CollectionJobOut(
        id=job.id,
        retailer_id=job.retailer_id,
        retailer_name=retailer.name,
        job_type=job.job_type,
        status=job.status,
        query=job.query,
        progress_current=job.progress_current,
        progress_total=job.progress_total,
        items_collected=job.items_collected,
        error_message=job.error_message,
        started_at=job.started_at,
        finished_at=job.finished_at,
        created_at=job.created_at,
    )


@router.get("/jobs/{job_id}", response_model=CollectionJobOut)
def get_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(CollectionJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    retailer = db.get(Retailer, job.retailer_id) if job.retailer_id else None
    return CollectionJobOut(
        id=job.id,
        retailer_id=job.retailer_id,
        retailer_name=retailer.name if retailer else None,
        job_type=job.job_type,
        status=job.status,
        query=job.query,
        progress_current=job.progress_current,
        progress_total=job.progress_total,
        items_collected=job.items_collected,
        error_message=job.error_message,
        started_at=job.started_at,
        finished_at=job.finished_at,
        created_at=job.created_at,
    )
