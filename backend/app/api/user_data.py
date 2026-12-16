"""Saved products and price alerts."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user_data import PriceAlert, SavedProduct
from app.schemas.admin import (
    PriceAlertCreate,
    PriceAlertOut,
    SavedProductCreate,
    SavedProductOut,
)
from app.services.alerts import evaluate_alerts, list_alerts, list_saved

router = APIRouter(tags=["user"])


@router.get("/saved", response_model=list[SavedProductOut])
def get_saved(client_key: str, db: Session = Depends(get_db)):
    return list_saved(db, client_key)


@router.post("/saved", response_model=SavedProductOut)
def save_product(payload: SavedProductCreate, db: Session = Depends(get_db)):
    if not payload.product_id and not payload.variant_id:
        raise HTTPException(status_code=400, detail="product_id or variant_id required")
    row = SavedProduct(
        client_key=payload.client_key,
        product_id=payload.product_id,
        variant_id=payload.variant_id,
        notes=payload.notes,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return list_saved(db, payload.client_key)[0]


@router.delete("/saved/{saved_id}")
def delete_saved(saved_id: int, client_key: str, db: Session = Depends(get_db)):
    row = db.get(SavedProduct, saved_id)
    if not row or row.client_key != client_key:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(row)
    db.commit()
    return {"message": "deleted"}


@router.get("/alerts", response_model=list[PriceAlertOut])
def get_alerts(client_key: str, db: Session = Depends(get_db)):
    return list_alerts(db, client_key)


@router.post("/alerts", response_model=PriceAlertOut)
def create_alert(payload: PriceAlertCreate, db: Session = Depends(get_db)):
    row = PriceAlert(
        client_key=payload.client_key,
        product_id=payload.product_id,
        variant_id=payload.variant_id,
        target_price_aud=payload.target_price_aud,
        use_delivered_price=payload.use_delivered_price,
        label=payload.label,
    )
    db.add(row)
    db.commit()
    return list_alerts(db, payload.client_key)[0]


@router.delete("/alerts/{alert_id}")
def delete_alert(alert_id: int, client_key: str, db: Session = Depends(get_db)):
    row = db.get(PriceAlert, alert_id)
    if not row or row.client_key != client_key:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(row)
    db.commit()
    return {"message": "deleted"}


@router.post("/alerts/evaluate", response_model=list[PriceAlertOut])
def run_evaluate(client_key: str, db: Session = Depends(get_db)):
    return evaluate_alerts(db, client_key=client_key)
