"""Best deals endpoints."""

from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.product import DealResult
from app.services.deals import get_deals

router = APIRouter(prefix="/deals", tags=["deals"])


@router.get("", response_model=PaginatedResponse[DealResult])
def deals(
    category: str | None = None,
    brand: str | None = None,
    retailer: str | None = None,
    condition: str | None = None,
    min_discount: float | None = Query(None, ge=0, le=100),
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=100),
    db: Session = Depends(get_db),
):
    return get_deals(
        db,
        category=category,
        brand=brand,
        retailer=retailer,
        condition=condition,
        min_discount=min_discount,
        min_price=min_price,
        max_price=max_price,
        page=page,
        page_size=page_size,
    )
