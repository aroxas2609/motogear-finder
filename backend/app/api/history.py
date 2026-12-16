"""Price history endpoints."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.listing import PriceHistory, RetailerListing
from app.models.retailer import Retailer
from app.schemas.product import PriceHistoryPoint, PriceHistoryResponse

router = APIRouter(prefix="/history", tags=["history"])


@router.get("", response_model=PriceHistoryResponse)
def price_history(
    listing_id: int | None = None,
    variant_id: int | None = None,
    range: str = Query("30d", pattern="^(7d|30d|90d|all)$"),
    db: Session = Depends(get_db),
):
    if not listing_id and not variant_id:
        raise HTTPException(status_code=400, detail="listing_id or variant_id required")

    stmt = select(PriceHistory, Retailer).join(
        Retailer, Retailer.id == PriceHistory.retailer_id
    )
    if listing_id:
        stmt = stmt.where(PriceHistory.listing_id == listing_id)
    if variant_id:
        stmt = stmt.where(PriceHistory.variant_id == variant_id)

    now = datetime.now(timezone.utc)
    if range != "all":
        days = {"7d": 7, "30d": 30, "90d": 90}[range]
        cutoff = now - timedelta(days=days)
        stmt = stmt.where(PriceHistory.recorded_at >= cutoff)

    rows = db.execute(stmt.order_by(PriceHistory.recorded_at.asc())).all()
    points = [
        PriceHistoryPoint(
            recorded_at=h.recorded_at,
            price_aud=h.price_aud,
            total_delivered_aud=h.total_delivered_aud,
            in_stock=h.in_stock,
            retailer_slug=r.slug,
        )
        for h, r in rows
    ]
    aud = [p.price_aud for p in points if p.price_aud is not None]
    return PriceHistoryResponse(
        variant_id=variant_id,
        listing_id=listing_id,
        range=range,
        lowest=min(aud) if aud else None,
        highest=max(aud) if aud else None,
        current=aud[-1] if aud else None,
        points=points,
    )
