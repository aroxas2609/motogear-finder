"""Product matching across retailers with confidence scoring."""

from __future__ import annotations

from dataclasses import dataclass

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.listing import RetailerListing
from app.models.product import Product, ProductMatchReview, ProductVariant
from app.services.normalise import (
    infer_category,
    normalise_brand,
    normalise_colour,
    normalise_condition,
    normalise_name,
    normalise_size,
)

settings = get_settings()


@dataclass
class MatchResult:
    product: Product | None
    variant: ProductVariant | None
    confidence: float
    rationale: str
    needs_review: bool = False


def _token_sort_ratio(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    return fuzz.token_sort_ratio(a, b) / 100.0


def score_listing_against_product(listing: RetailerListing, product: Product) -> tuple[float, str]:
    reasons: list[str] = []
    score = 0.0

    if listing.gtin and product.gtin and listing.gtin == product.gtin:
        return 1.0, "Exact GTIN match"

    if listing.mpn and product.mpn and listing.mpn.lower() == product.mpn.lower():
        if normalise_brand(listing.brand) == normalise_brand(product.brand):
            return 0.98, "Exact MPN + brand match"
        score += 0.55
        reasons.append("MPN match")

    brand_l = normalise_brand(listing.brand)
    brand_p = normalise_brand(product.brand)
    if brand_l and brand_p:
        if brand_l.lower() == brand_p.lower():
            score += 0.25
            reasons.append("brand")
        else:
            score -= 0.35
            reasons.append("brand mismatch")

    name_score = _token_sort_ratio(normalise_name(listing.title), product.normalised_name)
    score += 0.45 * name_score
    reasons.append(f"name:{name_score:.2f}")

    if listing.model and product.model:
        model_score = _token_sort_ratio(normalise_name(listing.model), normalise_name(product.model))
        score += 0.2 * model_score
        reasons.append(f"model:{model_score:.2f}")

    if listing.category and product.category and listing.category == product.category:
        score += 0.05
        reasons.append("category")

    return max(0.0, min(score, 0.99)), ", ".join(reasons)


def find_best_match(db: Session, listing: RetailerListing) -> MatchResult:
    # Strong identifier first
    if listing.gtin:
        product = db.scalar(select(Product).where(Product.gtin == listing.gtin))
        if product:
            variant = _get_or_create_variant(db, product, listing)
            return MatchResult(product, variant, 1.0, "Exact GTIN match")

    candidates = list(db.scalars(select(Product).limit(500)).all())
    best_product: Product | None = None
    best_score = 0.0
    best_rationale = "no candidates"

    for product in candidates:
        score, rationale = score_listing_against_product(listing, product)
        if score > best_score:
            best_score = score
            best_product = product
            best_rationale = rationale

    # Strong brand + model agreement identifies the same product family.
    # Size/colour/condition still create distinct variants and are never collapsed.
    strong_identity = False
    if best_product and listing.brand and best_product.brand and listing.model and best_product.model:
        brand_ok = normalise_brand(listing.brand) == normalise_brand(best_product.brand)
        model_ok = _token_sort_ratio(
            normalise_name(listing.model), normalise_name(best_product.model)
        ) >= 0.9
        strong_identity = brand_ok and model_ok

    # Same brand + very similar titles (common across AU shops with naming quirks).
    strong_title = False
    if best_product and listing.brand and best_product.brand:
        brand_ok = normalise_brand(listing.brand) == normalise_brand(best_product.brand)
        name_score = _token_sort_ratio(
            normalise_name(listing.title), best_product.normalised_name or ""
        )
        strong_title = brand_ok and name_score >= 0.82

    if best_product and (
        best_score >= settings.match_auto_merge_threshold
        or strong_identity
        or strong_title
    ):
        variant = _get_or_create_variant(db, best_product, listing)
        rationale = best_rationale
        if strong_identity and best_score < settings.match_auto_merge_threshold:
            rationale = f"{best_rationale}; strong brand+model identity"
        elif strong_title and best_score < settings.match_auto_merge_threshold:
            rationale = f"{best_rationale}; strong brand+title identity"
        return MatchResult(
            best_product,
            variant,
            max(best_score, 0.93 if (strong_identity or strong_title) else best_score),
            rationale,
        )

    if best_product and best_score >= settings.match_review_threshold:
        return MatchResult(
            None,
            None,
            best_score,
            best_rationale,
            needs_review=True,
        )

    # Create new product
    product = Product(
        brand=normalise_brand(listing.brand),
        name=listing.title,
        model=listing.model,
        category=listing.category or infer_category(listing.title),
        normalised_name=normalise_name(listing.title),
        image_url=listing.image_url,
        gtin=listing.gtin,
        mpn=listing.mpn,
    )
    db.add(product)
    db.flush()
    variant = _get_or_create_variant(db, product, listing)
    return MatchResult(product, variant, 1.0, "Created new product")


def _get_or_create_variant(db: Session, product: Product, listing: RetailerListing) -> ProductVariant:
    size = normalise_size(listing.size)
    colour = normalise_colour(listing.colour)
    condition = normalise_condition(listing.condition)

    existing = db.scalar(
        select(ProductVariant).where(
            ProductVariant.product_id == product.id,
            ProductVariant.size == size,
            ProductVariant.colour == colour,
            ProductVariant.condition == condition,
        )
    )
    if existing:
        return existing

    variant = ProductVariant(
        product_id=product.id,
        size=size,
        colour=colour,
        condition=condition,
        sku=listing.sku,
        gtin=listing.gtin,
        mpn=listing.mpn,
        image_url=listing.image_url,
    )
    db.add(variant)
    db.flush()
    return variant


def queue_match_review(
    db: Session,
    listing: RetailerListing,
    confidence: float,
    rationale: str,
    candidate_product_id: int | None = None,
) -> ProductMatchReview:
    review = ProductMatchReview(
        source_listing_id=listing.id,
        candidate_product_id=candidate_product_id,
        confidence=confidence,
        status="pending",
        rationale=rationale,
    )
    db.add(review)
    return review
