"""Price history and deals tests using fixtures."""

from datetime import datetime, timezone
from decimal import Decimal

from app.models.listing import PriceHistory, RetailerListing
from sqlalchemy import select


def test_price_history(client, sample_catalog, db):
    listing = db.scalar(
        select(RetailerListing).where(RetailerListing.external_id == "TEST-AMX-NXR2-M")
    )
    db.add(
        PriceHistory(
            listing_id=listing.id,
            variant_id=listing.variant_id,
            retailer_id=listing.retailer_id,
            price=Decimal("850.00"),
            currency="AUD",
            price_aud=Decimal("850.00"),
            recorded_at=datetime.now(timezone.utc),
        )
    )
    db.add(
        PriceHistory(
            listing_id=listing.id,
            variant_id=listing.variant_id,
            retailer_id=listing.retailer_id,
            price=Decimal("799.00"),
            currency="AUD",
            price_aud=Decimal("799.00"),
            recorded_at=datetime.now(timezone.utc),
        )
    )
    db.commit()

    res = client.get("/api/v1/history", params={"listing_id": listing.id, "range": "all"})
    assert res.status_code == 200
    data = res.json()
    assert float(data["lowest"]) == 799.0
    assert float(data["highest"]) == 850.0
    assert len(data["points"]) >= 2


def test_deals_require_verified_discount(client, sample_catalog, db):
    listing = db.scalar(
        select(RetailerListing).where(RetailerListing.external_id == "TEST-AMX-NXR2-M")
    )
    listing.original_price = Decimal("999.00")
    listing.is_clearance = True
    db.commit()

    res = client.get("/api/v1/deals")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 1
    assert data["items"][0]["discount_percent"] is not None
