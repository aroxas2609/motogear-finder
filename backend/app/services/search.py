"""Product search using SQLite FTS5 with SQL fallback and ranking."""

from __future__ import annotations

import math
import re
from decimal import Decimal

from sqlalchemy import Select, and_, func, or_, select, text
from sqlalchemy.orm import Session, joinedload

from app.models.listing import RetailerListing
from app.models.product import Product, ProductVariant
from app.models.retailer import Retailer
from app.schemas.common import PaginatedResponse
from app.schemas.product import ListingOffer, ProductDetail, ProductSearchResult, ProductVariantSummary
from app.services.normalise import normalise_name
from app.services.pricing import discount_percent


def ensure_fts(db: Session) -> None:
    """Create FTS5 virtual table and triggers if missing."""
    db.execute(
        text(
            """
            CREATE VIRTUAL TABLE IF NOT EXISTS products_fts USING fts5(
                product_id UNINDEXED,
                brand,
                name,
                model,
                category,
                normalised_name,
                gtin,
                mpn,
                tokenize='porter unicode61'
            )
            """
        )
    )
    db.commit()


def rebuild_fts(db: Session) -> None:
    ensure_fts(db)
    db.execute(text("DELETE FROM products_fts"))
    products = db.scalars(select(Product)).all()
    for p in products:
        db.execute(
            text(
                """
                INSERT INTO products_fts(
                    product_id, brand, name, model, category, normalised_name, gtin, mpn
                ) VALUES (
                    :product_id, :brand, :name, :model, :category, :normalised_name, :gtin, :mpn
                )
                """
            ),
            {
                "product_id": p.id,
                "brand": p.brand or "",
                "name": p.name or "",
                "model": p.model or "",
                "category": p.category or "",
                "normalised_name": p.normalised_name or "",
                "gtin": p.gtin or "",
                "mpn": p.mpn or "",
            },
        )
    db.commit()


def index_product(db: Session, product: Product) -> None:
    ensure_fts(db)
    db.execute(text("DELETE FROM products_fts WHERE product_id = :id"), {"id": product.id})
    db.execute(
        text(
            """
            INSERT INTO products_fts(
                product_id, brand, name, model, category, normalised_name, gtin, mpn
            ) VALUES (
                :product_id, :brand, :name, :model, :category, :normalised_name, :gtin, :mpn
            )
            """
        ),
        {
            "product_id": product.id,
            "brand": product.brand or "",
            "name": product.name or "",
            "model": product.model or "",
            "category": product.category or "",
            "normalised_name": product.normalised_name or "",
            "gtin": product.gtin or "",
            "mpn": product.mpn or "",
        },
    )


def _expand_token(token: str) -> str:
    """Expand compact model tokens like NXR2 into FTS-friendly alternatives."""
    token = token.strip()
    if not token:
        return ""
    parts = re.match(r"^([A-Za-z]+)[-_]?(\d+[A-Za-z0-9]*)$", token)
    if parts:
        letters, digits = parts.group(1), parts.group(2)
        # Match NXR2, NXR-2, or separate NXR + 2 tokens present in titles
        return f'({token}* OR {letters}* OR ({letters}* AND {digits}*))'
    return f"{token}*"


def _fts_query(q: str) -> str:
    tokens = re.findall(r"[A-Za-z0-9\-+]+", q)
    if not tokens:
        return ""
    # AND across expanded tokens (prefix / model-number tolerant)
    return " AND ".join(_expand_token(t) for t in tokens if _expand_token(t))


def search_products(
    db: Session,
    *,
    q: str = "",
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
    sort: str = "lowest_delivered",
    page: int = 1,
    page_size: int = 24,
) -> PaginatedResponse[ProductSearchResult]:
    ensure_fts(db)
    page = max(1, page)
    page_size = min(max(1, page_size), 100)

    product_ids: list[int] | None = None
    scores: dict[int, float] = {}

    if q.strip():
        fts_q = _fts_query(q)
        try:
            rows = db.execute(
                text(
                    """
                    SELECT product_id, bm25(products_fts) AS rank
                    FROM products_fts
                    WHERE products_fts MATCH :q
                    ORDER BY rank
                    LIMIT 500
                    """
                ),
                {"q": fts_q},
            ).all()
            product_ids = [int(r[0]) for r in rows]
            # bm25: lower is better; convert to score
            for pid, rank in rows:
                scores[int(pid)] = 1.0 / (1.0 + abs(float(rank)))
        except Exception:
            rows = []
            product_ids = []

        if not product_ids:
            # Fallback LIKE / normalised search (handles NXR2 vs "NXR 2")
            like = f"%{q.strip()}%"
            norm = normalise_name(q)
            norm_compact = norm.replace(" ", "")
            products = db.scalars(
                select(Product).where(
                    or_(
                        Product.name.ilike(like),
                        Product.brand.ilike(like),
                        Product.model.ilike(like),
                        Product.normalised_name.ilike(f"%{norm}%"),
                        Product.normalised_name.ilike(f"%{norm_compact}%"),
                        func.replace(Product.normalised_name, " ", "").ilike(f"%{norm_compact}%"),
                        Product.gtin == q.strip(),
                        Product.mpn.ilike(like),
                    )
                )
            ).all()
            product_ids = [p.id for p in products]
            for p in products:
                scores[p.id] = max(scores.get(p.id, 0.0), 0.55)

    # Aggregate offers per product/variant for result cards
    stmt: Select = (
        select(Product, ProductVariant, RetailerListing, Retailer)
        .join(ProductVariant, ProductVariant.product_id == Product.id)
        .join(RetailerListing, RetailerListing.variant_id == ProductVariant.id)
        .join(Retailer, Retailer.id == RetailerListing.retailer_id)
        .where(Retailer.enabled.is_(True))
    )

    if product_ids is not None:
        if not product_ids:
            return PaginatedResponse(items=[], total=0, page=page, page_size=page_size, pages=0)
        stmt = stmt.where(Product.id.in_(product_ids))

    if brand:
        stmt = stmt.where(Product.brand.ilike(brand))
    if category:
        stmt = stmt.where(Product.category.ilike(category))
    if size:
        stmt = stmt.where(ProductVariant.size.ilike(size))
    if colour:
        stmt = stmt.where(ProductVariant.colour.ilike(f"%{colour}%"))
    if condition:
        stmt = stmt.where(ProductVariant.condition == condition)
    if retailer:
        stmt = stmt.where(Retailer.slug == retailer)
    if region == "AU":
        stmt = stmt.where(Retailer.region == "AU")
    elif region == "international":
        stmt = stmt.where(Retailer.region == "international")
    elif region == "marketplace":
        stmt = stmt.where(Retailer.is_marketplace.is_(True))
    if in_stock is True:
        stmt = stmt.where(RetailerListing.in_stock.is_(True))
    if clearance is True:
        stmt = stmt.where(RetailerListing.is_clearance.is_(True))
    if min_price is not None:
        stmt = stmt.where(RetailerListing.price_aud >= min_price)
    if max_price is not None:
        stmt = stmt.where(RetailerListing.price_aud <= max_price)

    rows = db.execute(stmt).all()

    # Group by variant for distinct purchasable items
    grouped: dict[int, dict] = {}
    for product, variant, listing, retailer_row in rows:
        key = variant.id
        entry = grouped.get(key)
        if entry is None:
            entry = {
                "product": product,
                "variant": variant,
                "listings": [],
                "retailers": set(),
            }
            grouped[key] = entry
        entry["listings"].append(listing)
        entry["retailers"].add(retailer_row.slug)

    results: list[ProductSearchResult] = []
    for entry in grouped.values():
        product: Product = entry["product"]
        variant: ProductVariant = entry["variant"]
        listings: list[RetailerListing] = entry["listings"]
        priced = [l for l in listings if l.price_aud is not None]
        delivered = [l for l in listings if l.total_delivered_aud is not None]
        cheapest = min((l.price_aud for l in priced), default=None)
        cheapest_delivered = min((l.total_delivered_aud for l in delivered), default=None)
        delivered_winner = (
            min(delivered, key=lambda l: l.total_delivered_aud)  # type: ignore[arg-type, return-value]
            if delivered
            else None
        )
        last_checked = max((l.last_checked_at for l in listings if l.last_checked_at), default=None)
        any_stale = any(l.is_stale for l in listings)
        stock_vals = [l.in_stock for l in listings if l.in_stock is not None]
        results.append(
            ProductSearchResult(
                id=product.id,
                brand=product.brand,
                name=product.name,
                model=product.model,
                category=product.category,
                image_url=variant.image_url or product.image_url,
                condition=variant.condition,
                size=variant.size,
                colour=variant.colour,
                variant_id=variant.id,
                offer_count=len(listings),
                retailer_count=len(entry["retailers"]),
                cheapest_price_aud=cheapest,
                cheapest_delivered_aud=cheapest_delivered,
                delivered_price_available=cheapest_delivered is not None,
                delivered_is_estimated=bool(
                    delivered_winner and getattr(delivered_winner, "shipping_estimated", False)
                ),
                in_stock=any(stock_vals) if stock_vals else None,
                is_clearance=any(l.is_clearance for l in listings),
                last_checked_at=last_checked,
                is_stale=any_stale,
                score=scores.get(product.id),
            )
        )

    def sort_key(item: ProductSearchResult):
        if sort == "lowest_price":
            return (item.cheapest_price_aud is None, item.cheapest_price_aud or Decimal("999999"))
        if sort == "lowest_delivered":
            return (
                item.cheapest_delivered_aud is None,
                item.cheapest_delivered_aud or Decimal("999999"),
                item.cheapest_price_aud or Decimal("999999"),
            )
        if sort == "highest_discount":
            return (0,)  # filled below via deals path; keep stable
        if sort == "recent":
            ts = item.last_checked_at.timestamp() if item.last_checked_at else 0
            return (-ts,)
        if sort == "name":
            return ((item.brand or "").lower(), item.name.lower())
        if sort == "relevance":
            return (-(item.score or 0),)
        return (
            item.cheapest_delivered_aud is None,
            item.cheapest_delivered_aud or Decimal("999999"),
        )

    if sort == "relevance" and q.strip():
        results.sort(key=lambda r: (-(r.score or 0), r.name))
    else:
        results.sort(key=sort_key)

    total = len(results)
    pages = max(1, math.ceil(total / page_size)) if total else 0
    start = (page - 1) * page_size
    end = start + page_size
    return PaginatedResponse(
        items=results[start:end],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


def _listing_to_offer(listing: RetailerListing, retailer: Retailer) -> ListingOffer:
    from app.services.affiliate import affiliate_configured, wrap_affiliate_url
    from app.services.normalise import extract_colour_from_title, extract_colour_from_url

    colour = listing.colour or extract_colour_from_url(
        listing.product_url, listing.title
    ) or extract_colour_from_title(listing.title or "")

    return ListingOffer(
        id=listing.id,
        retailer_id=retailer.id,
        retailer_slug=retailer.slug,
        retailer_name=retailer.name,
        retailer_region=retailer.region,
        is_marketplace=retailer.is_marketplace,
        title=listing.title,
        brand=listing.brand,
        model=listing.model,
        size=listing.size,
        colour=colour,
        condition=listing.condition,
        currency=listing.currency,
        price=listing.price,
        price_aud=listing.price_aud,
        original_price=listing.original_price,
        shipping_cost_aud=listing.shipping_cost_aud,
        import_charges_aud=listing.import_charges_aud,
        total_delivered_aud=listing.total_delivered_aud,
        shipping_known=listing.shipping_known,
        shipping_estimated=bool(getattr(listing, "shipping_estimated", False)),
        shipping_note=getattr(listing, "shipping_note", None),
        delivered_price_available=listing.total_delivered_aud is not None,
        ship_to="Australia (mainland)",
        in_stock=listing.in_stock,
        is_clearance=listing.is_clearance,
        is_stale=listing.is_stale,
        product_url=wrap_affiliate_url(listing.product_url, retailer.slug),
        is_affiliate=affiliate_configured(retailer.slug),
        image_url=listing.image_url,
        seller_name=listing.seller_name,
        location=listing.location,
        last_checked_at=listing.last_checked_at,
        discount_percent=discount_percent(listing.price, listing.original_price),
    )


def get_product_detail(db: Session, product_id: int, variant_id: int | None = None) -> ProductDetail | None:
    product = db.get(Product, product_id)
    if not product:
        return None

    variants = list(
        db.scalars(select(ProductVariant).where(ProductVariant.product_id == product_id)).all()
    )
    listings = (
        db.execute(
            select(RetailerListing, Retailer)
            .join(Retailer, Retailer.id == RetailerListing.retailer_id)
            .join(ProductVariant, ProductVariant.id == RetailerListing.variant_id)
            .where(ProductVariant.product_id == product_id)
            .options()
        )
        .all()
    )

    if variant_id:
        listings = [(l, r) for l, r in listings if l.variant_id == variant_id]

    offers = [_listing_to_offer(l, r) for l, r in listings if not r.is_marketplace]
    market = [_listing_to_offer(l, r) for l, r in listings if r.is_marketplace]

    def cheapest(pool: list[ListingOffer], *, delivered: bool, region: str | None = None):
        filtered = pool
        if region:
            filtered = [o for o in filtered if o.retailer_region == region]
        if delivered:
            priced = [o for o in filtered if o.total_delivered_aud is not None]
            if not priced:
                return None
            return min(priced, key=lambda o: o.total_delivered_aud)  # type: ignore[arg-type, return-value]
        priced = [o for o in filtered if o.price_aud is not None]
        if not priced:
            return None
        return min(priced, key=lambda o: o.price_aud)  # type: ignore[arg-type, return-value]

    variant_summaries: list[ProductVariantSummary] = []
    for v in variants:
        v_listings = [l for l, _ in listings if l.variant_id == v.id] if variant_id is None else (
            [l for l, _ in listings if l.variant_id == v.id]
        )
        # Always compute from all variant listings
        all_v = (
            db.execute(
                select(RetailerListing).where(RetailerListing.variant_id == v.id)
            )
            .scalars()
            .all()
        )
        priced = [l.price_aud for l in all_v if l.price_aud is not None]
        delivered = [l.total_delivered_aud for l in all_v if l.total_delivered_aud is not None]
        variant_summaries.append(
            ProductVariantSummary(
                id=v.id,
                size=v.size,
                colour=v.colour,
                condition=v.condition,
                image_url=v.image_url,
                offer_count=len(all_v),
                cheapest_price_aud=min(priced) if priced else None,
                cheapest_delivered_aud=min(delivered) if delivered else None,
                delivered_price_available=bool(delivered),
            )
        )

    safety = None
    if product.category and "helmet" in product.category.lower():
        used_offers = [o for o in market if o.condition == "used"]
        if used_offers:
            safety = (
                "Safety warning: second-hand motorcycle helmets may have unknown impact history. "
                "Do not buy a used helmet unless you can verify its condition and certification."
            )

    # Search links for retailers without offers
    from app.retailers.registry import build_search_links

    from app.services.affiliate import disclosure_text

    query = " ".join(filter(None, [product.brand, product.model or product.name]))
    search_links = build_search_links(db, query)

    return ProductDetail(
        id=product.id,
        brand=product.brand,
        name=product.name,
        model=product.model,
        category=product.category,
        description=product.description,
        image_url=product.image_url,
        gtin=product.gtin,
        mpn=product.mpn,
        variants=variant_summaries,
        offers=sorted(
            offers,
            key=lambda o: (
                o.total_delivered_aud is None,
                o.total_delivered_aud or Decimal("999999"),
                o.price_aud or Decimal("999999"),
            ),
        ),
        marketplace_offers=market,
        cheapest_delivered=cheapest(offers, delivered=True),
        cheapest_australian=cheapest(offers, delivered=True, region="AU")
        or cheapest(offers, delivered=False, region="AU"),
        cheapest_international=cheapest(offers, delivered=True, region="international")
        or cheapest(offers, delivered=False, region="international"),
        search_links=search_links,
        safety_warning=safety,
        affiliate_disclosure=disclosure_text(),
    )
