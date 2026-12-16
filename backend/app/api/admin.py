"""Protected admin dashboard API."""

from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.models.collection import CollectionJob, CollectionLog
from app.models.exchange_rate import ExchangeRate
from app.models.listing import RetailerListing
from app.models.product import Product, ProductMatchReview
from app.models.retailer import Retailer
from app.schemas.admin import (
    AdminDashboard,
    AdminLogin,
    AdminToken,
    CollectionJobOut,
    CollectionLogOut,
    MatchReviewDecision,
    MatchReviewOut,
    RetailerOut,
    RetailerUpdate,
    StartCollectionRequest,
)
from app.services.auth import create_access_token, require_admin, verify_admin_password
from app.services.collection import run_collection_job
from app.services.currency import refresh_rates
from app.services.search import rebuild_fts

router = APIRouter(prefix="/admin", tags=["admin"])


def _run_job(job_id: int, max_items: int) -> None:
    db = SessionLocal()
    try:
        run_collection_job(db, job_id, max_items=max_items)
    finally:
        db.close()


@router.post("/login", response_model=AdminToken)
def login(payload: AdminLogin):
    if not verify_admin_password(payload.username, payload.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return AdminToken(access_token=create_access_token(payload.username))


@router.get("/dashboard", response_model=AdminDashboard)
def dashboard(db: Session = Depends(get_db), _: str = Depends(require_admin)):
    retailers = list(db.scalars(select(Retailer).order_by(Retailer.name)).all())
    jobs = list(
        db.scalars(select(CollectionJob).order_by(CollectionJob.created_at.desc()).limit(20)).all()
    )
    recent = []
    for job in jobs:
        retailer = db.get(Retailer, job.retailer_id) if job.retailer_id else None
        recent.append(
            CollectionJobOut(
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
        )
    rates = list(db.scalars(select(ExchangeRate)).all())
    return AdminDashboard(
        retailers=[RetailerOut.model_validate(r) for r in retailers],
        recent_jobs=recent,
        totals={
            "products": db.scalar(select(func.count()).select_from(Product)) or 0,
            "offers": db.scalar(select(func.count()).select_from(RetailerListing)) or 0,
            "retailers": len(retailers),
            "pending_match_reviews": db.scalar(
                select(func.count())
                .select_from(ProductMatchReview)
                .where(ProductMatchReview.status == "pending")
            )
            or 0,
            "failed_jobs": db.scalar(
                select(func.count())
                .select_from(CollectionJob)
                .where(CollectionJob.status == "failed")
            )
            or 0,
        },
        exchange_rates=[
            {
                "base": r.base_currency,
                "quote": r.quote_currency,
                "rate": float(r.rate),
                "fetched_at": r.fetched_at.isoformat() if r.fetched_at else None,
                "is_stale": r.is_stale,
                "source": r.source,
                "rate_date": r.rate_date,
            }
            for r in rates
        ],
    )


@router.patch("/retailers/{slug}", response_model=RetailerOut)
def update_retailer(
    slug: str,
    payload: RetailerUpdate,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    retailer = db.scalar(select(Retailer).where(Retailer.slug == slug))
    if not retailer:
        raise HTTPException(status_code=404, detail="Retailer not found")
    if payload.enabled is not None:
        retailer.enabled = payload.enabled
    if payload.rate_limit_seconds is not None:
        retailer.rate_limit_seconds = payload.rate_limit_seconds
    if payload.status_notes is not None:
        retailer.status_notes = payload.status_notes
    db.commit()
    db.refresh(retailer)
    return retailer


@router.post("/collections", response_model=CollectionJobOut)
def start_collection(
    payload: StartCollectionRequest,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    retailer = None
    if payload.retailer_slug:
        retailer = db.scalar(select(Retailer).where(Retailer.slug == payload.retailer_slug))
        if not retailer:
            raise HTTPException(status_code=404, detail="Retailer not found")
        if not retailer.enabled:
            raise HTTPException(status_code=400, detail="Retailer disabled")

    job = CollectionJob(
        retailer_id=retailer.id if retailer else None,
        job_type=payload.job_type,
        status="pending",
        query=payload.query,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    background.add_task(_run_job, job.id, payload.max_items)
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


@router.get("/collections/{job_id}/logs", response_model=list[CollectionLogOut])
def job_logs(job_id: int, db: Session = Depends(get_db), _: str = Depends(require_admin)):
    return list(
        db.scalars(
            select(CollectionLog)
            .where(CollectionLog.job_id == job_id)
            .order_by(CollectionLog.created_at.asc())
        ).all()
    )


@router.post("/collections/{job_id}/retry", response_model=CollectionJobOut)
def retry_job(
    job_id: int,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    old = db.get(CollectionJob, job_id)
    if not old:
        raise HTTPException(status_code=404, detail="Job not found")
    job = CollectionJob(
        retailer_id=old.retailer_id,
        job_type=old.job_type,
        status="pending",
        query=old.query,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    background.add_task(_run_job, job.id, 30)
    retailer = db.get(Retailer, job.retailer_id) if job.retailer_id else None
    return CollectionJobOut(
        id=job.id,
        retailer_id=job.retailer_id,
        retailer_name=retailer.name if retailer else None,
        job_type=job.job_type,
        status=job.status,
        query=job.query,
        progress_current=0,
        progress_total=0,
        items_collected=0,
        error_message=None,
        started_at=None,
        finished_at=None,
        created_at=job.created_at,
    )


@router.get("/match-reviews", response_model=list[MatchReviewOut])
def match_reviews(db: Session = Depends(get_db), _: str = Depends(require_admin)):
    return list(
        db.scalars(
            select(ProductMatchReview)
            .where(ProductMatchReview.status == "pending")
            .order_by(ProductMatchReview.created_at.desc())
        ).all()
    )


@router.post("/match-reviews/{review_id}")
def decide_match(
    review_id: int,
    payload: MatchReviewDecision,
    db: Session = Depends(get_db),
    _: str = Depends(require_admin),
):
    review = db.get(ProductMatchReview, review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    if payload.decision not in {"approve", "reject"}:
        raise HTTPException(status_code=400, detail="decision must be approve or reject")
    review.status = "approved" if payload.decision == "approve" else "rejected"
    review.reviewed_at = datetime.now(timezone.utc)
    if payload.decision == "approve" and payload.merge_into_product_id:
        listing = db.get(RetailerListing, review.source_listing_id)
        product = db.get(Product, payload.merge_into_product_id)
        if listing and product:
            from app.services.matching import _get_or_create_variant

            variant = _get_or_create_variant(db, product, listing)
            listing.variant_id = variant.id
    db.commit()
    return {"message": f"Review {review.status}"}


@router.post("/exchange-rates/refresh")
def refresh_fx(db: Session = Depends(get_db), _: str = Depends(require_admin)):
    rows = refresh_rates(db)
    return {"message": f"Updated {len(rows)} rates"}


@router.post("/search/reindex")
def reindex(db: Session = Depends(get_db), _: str = Depends(require_admin)):
    rebuild_fts(db)
    return {"message": "FTS index rebuilt"}
