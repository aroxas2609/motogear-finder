"""Pytest fixtures. Test data is clearly synthetic and isolated from production DB."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from decimal import Decimal

# Must set before app imports
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["ADMIN_USERNAME"] = "admin"
os.environ["ADMIN_PASSWORD"] = "testpass"
os.environ["ADMIN_SECRET_KEY"] = "test-secret"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool as _StaticPool

from app.config import get_settings

get_settings.cache_clear()

# Rebuild engine with StaticPool so in-memory DB is shared across connections
from app import database as database_module
from app.database import Base, get_db

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=_StaticPool,
)
database_module.engine = engine
database_module.SessionLocal = sessionmaker(
    bind=engine, autocommit=False, autoflush=False
)

from app.main import app
from app.models.exchange_rate import ExchangeRate
from app.models.listing import RetailerListing
from app.models.product import Product, ProductVariant
from app.models.retailer import Retailer
from app.retailers.registry import seed_retailers
from app.services.pricing import recalculate_listing_prices
from app.services.search import ensure_fts, index_product, rebuild_fts


@pytest.fixture()
def db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    session = database_module.SessionLocal()
    seed_retailers(session)
    ensure_fts(session)
    session.add(
        ExchangeRate(
            base_currency="AUD",
            quote_currency="AUD",
            rate=Decimal("1"),
            source="identity",
            rate_date="2026-03-16",
            fetched_at=datetime.now(timezone.utc),
            is_stale=False,
        )
    )
    session.add(
        ExchangeRate(
            base_currency="GBP",
            quote_currency="AUD",
            rate=Decimal("2.00"),
            source="test-fixture",
            rate_date="2026-03-16",
            fetched_at=datetime.now(timezone.utc),
            is_stale=False,
        )
    )
    session.add(
        ExchangeRate(
            base_currency="EUR",
            quote_currency="AUD",
            rate=Decimal("1.65"),
            source="test-fixture",
            rate_date="2026-03-16",
            fetched_at=datetime.now(timezone.utc),
            is_stale=False,
        )
    )
    session.commit()
    yield session
    session.close()


@pytest.fixture()
def client(db):
    def _override():
        session = database_module.SessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture()
def sample_catalog(db):
    """Deterministic TEST FIXTURE listings — not real retailer prices."""
    amx = db.scalar(select(Retailer).where(Retailer.slug == "amx-superstores"))
    mx = db.scalar(select(Retailer).where(Retailer.slug == "mxstore"))
    fc = db.scalar(select(Retailer).where(Retailer.slug == "fc-moto"))
    ebay = db.scalar(select(Retailer).where(Retailer.slug == "ebay-au"))

    product = Product(
        brand="Shoei",
        name="Shoei NXR2 Helmet Matte Black",
        model="NXR2",
        category="Helmets",
        normalised_name="shoei nxr2 matte black",
        image_url=None,
    )
    db.add(product)
    db.flush()
    variant = ProductVariant(
        product_id=product.id,
        size="M",
        colour="matte black",
        condition="new",
    )
    db.add(variant)
    db.flush()

    listings = [
        RetailerListing(
            retailer_id=amx.id,
            variant_id=variant.id,
            external_id="TEST-AMX-NXR2-M",
            title="Shoei NXR2 Helmet Matte Black Medium",
            brand="Shoei",
            model="NXR2",
            category="Helmets",
            size="M",
            colour="matte black",
            condition="new",
            product_url="https://example.test/amx/shoei-nxr2-m",
            currency="AUD",
            price=Decimal("799.00"),
            shipping_cost=Decimal("0"),
            shipping_known=True,
            in_stock=True,
        ),
        RetailerListing(
            retailer_id=mx.id,
            variant_id=variant.id,
            external_id="TEST-MX-NXR2-M",
            title="SHOEI NXR-2 Matt Black M",
            brand="Shoei",
            model="NXR2",
            category="Helmets",
            size="M",
            colour="matte black",
            condition="new",
            product_url="https://example.test/mxstore/shoei-nxr2-m",
            currency="AUD",
            price=Decimal("820.00"),
            shipping_cost=Decimal("15.00"),
            shipping_known=True,
            in_stock=True,
        ),
        RetailerListing(
            retailer_id=fc.id,
            variant_id=variant.id,
            external_id="TEST-FC-NXR2-M",
            title="Shoei NXR2 Full Face Helmet Black Size M",
            brand="Shoei",
            model="NXR2",
            category="Helmets",
            size="M",
            colour="black",
            condition="new",
            product_url="https://example.test/fc-moto/shoei-nxr2-m",
            currency="EUR",
            price=Decimal("450.00"),
            shipping_cost=None,
            shipping_known=False,
            in_stock=True,
        ),
    ]
    for listing in listings:
        db.add(listing)
        db.flush()
        recalculate_listing_prices(db, listing)

    used = ProductVariant(
        product_id=product.id,
        size="M",
        colour="matte black",
        condition="used",
    )
    db.add(used)
    db.flush()
    used_listing = RetailerListing(
        retailer_id=ebay.id,
        variant_id=used.id,
        external_id="TEST-EBAY-USED",
        title="Used Shoei NXR2 Matte Black M",
        brand="Shoei",
        model="NXR2",
        category="Helmets",
        size="M",
        colour="matte black",
        condition="used",
        product_url="https://example.test/ebay/used-nxr2",
        currency="AUD",
        price=Decimal("400.00"),
        shipping_known=False,
        seller_name="test-seller",
        location="Sydney NSW",
    )
    db.add(used_listing)
    db.flush()
    recalculate_listing_prices(db, used_listing)

    index_product(db, product)
    rebuild_fts(db)
    db.commit()
    return {"product": product, "variant": variant, "used_variant": used}
