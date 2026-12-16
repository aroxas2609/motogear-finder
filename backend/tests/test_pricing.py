"""Currency conversion and delivered price tests."""

from decimal import Decimal

from app.models.listing import RetailerListing
from app.models.retailer import Retailer
from app.services.pricing import recalculate_listing_prices
from sqlalchemy import select


def test_currency_conversion_eur_to_aud(db):
    fc = db.scalar(select(Retailer).where(Retailer.slug == "fc-moto"))
    listing = RetailerListing(
        retailer_id=fc.id,
        external_id="TEST-FX",
        title="Test Jacket",
        product_url="https://example.test/fx",
        currency="EUR",
        price=Decimal("100.00"),
        shipping_cost=Decimal("20.00"),
        shipping_known=True,
    )
    recalculate_listing_prices(db, listing)
    assert listing.price_aud == Decimal("165.00")
    assert listing.shipping_cost_aud == Decimal("33.00")
    assert listing.total_delivered_aud == Decimal("198.00")


def test_missing_shipping_blocks_delivered_total_for_international(db):
    fc = db.scalar(select(Retailer).where(Retailer.slug == "fc-moto"))
    listing = RetailerListing(
        retailer_id=fc.id,
        external_id="TEST-NOSHIP",
        title="Test Boots",
        product_url="https://example.test/noship",
        currency="EUR",
        price=Decimal("100.00"),
        shipping_known=False,
        shipping_cost=None,
    )
    recalculate_listing_prices(db, listing, retailer=fc)
    assert listing.price_aud == Decimal("165.00")
    assert listing.total_delivered_aud is None
    assert listing.shipping_estimated is False


def test_au_retailer_gets_estimated_delivered_total(db):
    mcas = db.scalar(select(Retailer).where(Retailer.slug == "mcas"))
    listing = RetailerListing(
        retailer_id=mcas.id,
        external_id="TEST-AU-SHIP",
        title="Test Helmet",
        product_url="https://example.test/au-ship",
        currency="AUD",
        price=Decimal("80.00"),
        shipping_known=False,
        shipping_cost=None,
    )
    recalculate_listing_prices(db, listing, retailer=mcas)
    assert listing.price_aud == Decimal("80.00")
    assert listing.shipping_known is True
    assert listing.shipping_estimated is True
    assert listing.shipping_cost_aud == Decimal("9.95")
    assert listing.total_delivered_aud == Decimal("89.95")


def test_au_free_shipping_threshold(db):
    mcas = db.scalar(select(Retailer).where(Retailer.slug == "mcas"))
    listing = RetailerListing(
        retailer_id=mcas.id,
        external_id="TEST-AU-FREE",
        title="Test Jacket",
        product_url="https://example.test/au-free",
        currency="AUD",
        price=Decimal("120.00"),
        shipping_known=False,
        shipping_cost=None,
    )
    recalculate_listing_prices(db, listing, retailer=mcas)
    assert listing.shipping_cost_aud == Decimal("0.00")
    assert listing.total_delivered_aud == Decimal("120.00")
    assert listing.shipping_estimated is True
