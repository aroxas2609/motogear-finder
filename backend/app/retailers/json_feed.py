"""Local/public JSON product feed importer.

Accepts a list of product objects from a local file path configured per retailer.
Useful for permitted public merchant feeds dropped into backend/data/feeds/.
Never fabricates prices — only imports what is present in the feed file.
"""

from __future__ import annotations

import json
import logging
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import quote_plus

from app.config import DATA_DIR
from app.retailers.base import CollectedOffer, CollectionResult, RetailerAdapter
from app.services.normalise import (
    extract_colour_from_title,
    extract_size_from_title,
    infer_category,
    normalise_brand,
)

logger = logging.getLogger(__name__)


class JsonFeedAdapter(RetailerAdapter):
    key = "json_feed"
    supports_live_search = False
    supports_collection = True

    def __init__(
        self,
        name: str,
        feed_filename: str,
        search_url_template: str,
        default_currency: str = "AUD",
    ):
        self.name = name
        self.feed_path = DATA_DIR / "feeds" / feed_filename
        self.search_url_template = search_url_template
        self.default_currency = default_currency

    def build_search_url(self, query: str) -> str:
        return self.search_url_template.format(query=quote_plus(query))

    def collect(self, query: str | None = None, max_items: int = 30) -> CollectionResult:
        if not self.feed_path.exists():
            return CollectionResult(
                offers=[],
                status="not_configured",
                message=(
                    f"No feed file at {self.feed_path}. "
                    "Place a permitted public product feed JSON there to enable collection."
                ),
                search_url=self.build_search_url(query or "motorcycle gear"),
            )

        try:
            payload = json.loads(self.feed_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            return CollectionResult(
                offers=[],
                status="temporarily_unavailable",
                message=f"Failed to read feed: {exc}",
                search_url=self.build_search_url(query or "motorcycle gear"),
            )

        items = payload if isinstance(payload, list) else payload.get("products") or payload.get("items") or []
        offers: list[CollectedOffer] = []
        for item in items:
            if len(offers) >= max_items:
                break
            if not isinstance(item, dict):
                continue
            title = item.get("title") or item.get("name")
            url = item.get("url") or item.get("product_url")
            if not title or not url:
                continue
            if query:
                hay = f"{title} {item.get('brand', '')}".lower()
                if query.lower() not in hay and not all(
                    t in hay for t in query.lower().split()[:2]
                ):
                    # keep if any token matches
                    tokens = query.lower().split()
                    if tokens and not any(t in hay for t in tokens):
                        continue
            price = None
            if item.get("price") is not None:
                try:
                    price = Decimal(str(item["price"]))
                except (InvalidOperation, ValueError):
                    price = None
            shipping = None
            shipping_known = False
            if item.get("shipping_cost") is not None:
                try:
                    shipping = Decimal(str(item["shipping_cost"]))
                    shipping_known = True
                except (InvalidOperation, ValueError):
                    shipping = None
            offers.append(
                CollectedOffer(
                    external_id=str(item.get("id") or item.get("sku") or url),
                    title=title,
                    product_url=url,
                    currency=str(item.get("currency") or self.default_currency),
                    price=price,
                    brand=normalise_brand(item.get("brand")),
                    model=item.get("model"),
                    category=item.get("category") or infer_category(title),
                    size=item.get("size") or extract_size_from_title(title),
                    colour=item.get("colour") or item.get("color") or extract_colour_from_title(title),
                    condition=str(item.get("condition") or "new"),
                    sku=item.get("sku"),
                    gtin=item.get("gtin") or item.get("ean"),
                    mpn=item.get("mpn"),
                    image_url=item.get("image_url") or item.get("image"),
                    original_price=(
                        Decimal(str(item["original_price"]))
                        if item.get("original_price") is not None
                        else None
                    ),
                    shipping_cost=shipping,
                    shipping_known=shipping_known,
                    in_stock=item.get("in_stock"),
                    is_clearance=bool(item.get("is_clearance", False)),
                    seller_name=item.get("seller_name"),
                    location=item.get("location"),
                    raw={"source": "json_feed", "file": str(self.feed_path.name)},
                )
            )

        if not offers:
            return CollectionResult(
                offers=[],
                status="limited",
                message="Feed loaded but no matching offers found.",
                search_url=self.build_search_url(query or "motorcycle gear"),
            )

        return CollectionResult(
            offers=offers,
            status="working",
            message=f"Imported {len(offers)} offers from local JSON feed {self.feed_path.name}.",
            search_url=self.build_search_url(query or "motorcycle gear"),
        )
