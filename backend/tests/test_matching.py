"""Product matching tests."""

from decimal import Decimal

from app.models.listing import RetailerListing
from app.models.retailer import Retailer
from app.services.matching import find_best_match, score_listing_against_product
from app.services.normalise import normalise_name, normalise_size, normalise_colour
from sqlalchemy import select


def test_normalise_helpers():
    assert "nxr2" in normalise_name("Shoei NXR-2 Helmet")
    assert normalise_size("EU 43") == "EU 43"
    assert normalise_size("size 43") == "EU 43"
    assert normalise_colour("Matt Black") == "matte black"


def test_high_confidence_name_match(sample_catalog, db):
    product = sample_catalog["product"]
    listing = RetailerListing(
        retailer_id=db.scalar(select(Retailer).where(Retailer.slug == "bikebiz")).id,
        external_id="TEST-MATCH",
        title="Shoei NXR2 Helmet Matte Black Medium",
        brand="Shoei",
        model="NXR2",
        size="M",
        colour="matte black",
        condition="new",
        product_url="https://example.test/bikebiz/nxr2",
        currency="AUD",
        price=Decimal("810"),
    )
    score, _ = score_listing_against_product(listing, product)
    assert score >= 0.75


def test_different_size_creates_new_variant(sample_catalog, db):
    amx = db.scalar(select(Retailer).where(Retailer.slug == "amx-superstores"))
    listing = RetailerListing(
        retailer_id=amx.id,
        external_id="TEST-SIZE-L",
        title="Shoei NXR2 Helmet Matte Black Large",
        brand="Shoei",
        model="NXR2",
        size="L",
        colour="matte black",
        condition="new",
        product_url="https://example.test/amx/nxr2-l",
        currency="AUD",
        price=Decimal("799"),
    )
    db.add(listing)
    db.flush()
    match = find_best_match(db, listing)
    assert match.variant is not None
    assert match.variant.size == "L"
    assert match.variant.id != sample_catalog["variant"].id


def test_never_merge_used_into_new_variant(sample_catalog, db):
    amx = db.scalar(select(Retailer).where(Retailer.slug == "amx-superstores"))
    listing = RetailerListing(
        retailer_id=amx.id,
        external_id="TEST-USED-SEP",
        title="Shoei NXR2 Helmet Matte Black Medium",
        brand="Shoei",
        model="NXR2",
        size="M",
        colour="matte black",
        condition="used",
        product_url="https://example.test/amx/nxr2-used",
        currency="AUD",
        price=Decimal("500"),
    )
    db.add(listing)
    db.flush()
    match = find_best_match(db, listing)
    assert match.variant is not None
    assert match.variant.condition == "used"
    assert match.variant.id != sample_catalog["variant"].id
