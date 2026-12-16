"""Public retailer listing endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.retailer import Retailer
from app.retailers.registry import build_search_links
from app.schemas.admin import RetailerOut

router = APIRouter(prefix="/retailers", tags=["retailers"])


@router.get("", response_model=list[RetailerOut])
def list_retailers(db: Session = Depends(get_db)):
    return list(db.scalars(select(Retailer).order_by(Retailer.name)).all())


@router.get("/search-links")
def search_links(q: str, db: Session = Depends(get_db)):
    return build_search_links(db, q)
