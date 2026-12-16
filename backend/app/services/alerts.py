"""Price alert evaluation (in-app)."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.listing import RetailerListing
from app.models.product import Product, ProductVariant
from app.models.user_data import PriceAlert, SavedProduct
from app.schemas.admin import PriceAlertOut, SavedProductOut


def list_saved(db: Session, client_key: str) -> list[SavedProductOut]:
    rows = db.scalars(
        select(SavedProduct).where(SavedProduct.client_key == client_key).order_by(SavedProduct.created_at.desc())
    ).all()
    out: list[SavedProductOut] = []
    for row in rows:
        product = db.get(Product, row.product_id) if row.product_id else None
        cheapest = None
        if row.variant_id:
            prices = db.scalars(
                select(RetailerListing.price_aud).where(
                    RetailerListing.variant_id == row.variant_id,
                    RetailerListing.price_aud.is_not(None),
                )
            ).all()
            if prices:
                cheapest = min(prices)
        out.append(
            SavedProductOut(
                id=row.id,
                client_key=row.client_key,
                product_id=row.product_id,
                variant_id=row.variant_id,
                notes=row.notes,
                created_at=row.created_at,
                product_name=product.name if product else None,
                brand=product.brand if product else None,
                image_url=product.image_url if product else None,
                cheapest_price_aud=cheapest,
            )
        )
    return out


def list_alerts(db: Session, client_key: str) -> list[PriceAlertOut]:
    rows = db.scalars(
        select(PriceAlert).where(PriceAlert.client_key == client_key).order_by(PriceAlert.created_at.desc())
    ).all()
    out: list[PriceAlertOut] = []
    for row in rows:
        product = db.get(Product, row.product_id) if row.product_id else None
        current = _current_price(db, row)
        out.append(
            PriceAlertOut(
                id=row.id,
                client_key=row.client_key,
                product_id=row.product_id,
                variant_id=row.variant_id,
                target_price_aud=row.target_price_aud,
                use_delivered_price=row.use_delivered_price,
                active=row.active,
                triggered=row.triggered,
                triggered_at=row.triggered_at,
                label=row.label,
                created_at=row.created_at,
                product_name=product.name if product else None,
                current_price_aud=current,
            )
        )
    return out


def _current_price(db: Session, alert: PriceAlert) -> Decimal | None:
    stmt = select(RetailerListing).where(RetailerListing.price_aud.is_not(None))
    if alert.variant_id:
        stmt = stmt.where(RetailerListing.variant_id == alert.variant_id)
    elif alert.product_id:
        stmt = stmt.join(ProductVariant, ProductVariant.id == RetailerListing.variant_id).where(
            ProductVariant.product_id == alert.product_id
        )
    else:
        return None
    listings = db.scalars(stmt).all()
    if not listings:
        return None
    if alert.use_delivered_price:
        delivered = [l.total_delivered_aud for l in listings if l.total_delivered_aud is not None]
        if delivered:
            return min(delivered)
    prices = [l.price_aud for l in listings if l.price_aud is not None]
    return min(prices) if prices else None


def evaluate_alerts(db: Session, client_key: str | None = None) -> list[PriceAlertOut]:
    stmt = select(PriceAlert).where(PriceAlert.active.is_(True))
    if client_key:
        stmt = stmt.where(PriceAlert.client_key == client_key)
    alerts = db.scalars(stmt).all()
    triggered: list[PriceAlertOut] = []
    for alert in alerts:
        current = _current_price(db, alert)
        if current is None:
            continue
        if current <= alert.target_price_aud:
            alert.triggered = True
            alert.triggered_at = datetime.now(timezone.utc)
            alert.last_notified_price = current
            db.commit()
            product = db.get(Product, alert.product_id) if alert.product_id else None
            triggered.append(
                PriceAlertOut(
                    id=alert.id,
                    client_key=alert.client_key,
                    product_id=alert.product_id,
                    variant_id=alert.variant_id,
                    target_price_aud=alert.target_price_aud,
                    use_delivered_price=alert.use_delivered_price,
                    active=alert.active,
                    triggered=alert.triggered,
                    triggered_at=alert.triggered_at,
                    label=alert.label,
                    created_at=alert.created_at,
                    product_name=product.name if product else None,
                    current_price_aud=current,
                )
            )
    return triggered
