"""Search and product endpoints."""

from decimal import Decimal

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.product import ProductDetail, ProductSearchResult
from app.services.live_search import (
    cached_search_snapshot,
    live_search_status,
    run_live_search_job,
    start_live_search,
)
from app.services.search import get_product_detail, search_products

router = APIRouter(prefix="/search", tags=["search"])


class LiveSearchRequest(BaseModel):
    q: str = Field(..., min_length=1, max_length=200)
    max_items_per_retailer: int = Field(default=12, ge=1, le=50)
    sort: str = Field(default="relevance", max_length=40)


class LiveSearchStartResponse(BaseModel):
    id: int
    status: str
    query: str | None
    message: str
    cached_results: PaginatedResponse[ProductSearchResult] | None = None
    search_links: list = Field(default_factory=list)
    live_retailers: list[str] = Field(default_factory=list)
    from_cache: bool = True
    refreshing: bool = True


@router.post("/live", response_model=LiveSearchStartResponse)
def live_search(
    payload: LiveSearchRequest,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """Start live scrape. Returns last-good cache immediately; poll for fresh offers."""
    try:
        job = start_live_search(
            db,
            payload.q,
            max_items_per_retailer=payload.max_items_per_retailer,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    snapshot = cached_search_snapshot(db, payload.q, sort=payload.sort)
    background.add_task(run_live_search_job, job.id, payload.max_items_per_retailer)
    return LiveSearchStartResponse(
        id=job.id,
        status=job.status,
        query=job.query,
        message=(
            "Showing cached matches now. Live scrape is refreshing a small set of "
            "reliable shops in the background."
        ),
        cached_results=snapshot["results"],
        search_links=snapshot["search_links"],
        live_retailers=snapshot["live_retailers"],
        from_cache=True,
        refreshing=True,
    )


@router.get("/live/{job_id}")
def live_search_job(
    job_id: int,
    sort: str = Query("relevance"),
    db: Session = Depends(get_db),
):
    data = live_search_status(db, job_id, sort=sort)
    if data.get("error") == "not_found":
        raise HTTPException(status_code=404, detail="Live search job not found")
    return data


@router.get("", response_model=PaginatedResponse[ProductSearchResult])
def search(
    q: str = Query("", max_length=200),
    brand: str | None = None,
    category: str | None = None,
    size: str | None = None,
    colour: str | None = None,
    condition: str | None = None,
    retailer: str | None = None,
    region: str | None = None,
    in_stock: bool | None = None,
    clearance: bool | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    sort: str = Query("lowest_delivered"),
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return search_products(
        db,
        q=q,
        brand=brand,
        category=category,
        size=size,
        colour=colour,
        condition=condition,
        retailer=retailer,
        region=region,
        in_stock=in_stock,
        clearance=clearance,
        min_price=min_price,
        max_price=max_price,
        sort=sort,
        page=page,
        page_size=page_size,
    )


@router.get("/products/{product_id}", response_model=ProductDetail)
def product_detail(
    product_id: int,
    variant_id: int | None = None,
    db: Session = Depends(get_db),
):
    detail = get_product_detail(db, product_id, variant_id=variant_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Product not found")
    return detail
