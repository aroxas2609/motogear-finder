"""Sportsbikeshop (UK) integration.

Live search uses the same public Algolia search endpoint embedded in their
storefront frontend (search-only API key + Referer). This is the query path
the website itself uses.

Product page refresh still uses permitted content_prod pages + JSON-LD.
Sitemap collection remains available as a fallback bulk import.

robots.txt notes:
- Disallows /motorcycle_parts/search/ and content_search
- Allows product pages under /motorcycle_parts/content_prod/
- Public storefront search is powered by Algolia (not the disallowed HTML search paths)
"""

from __future__ import annotations

import json
import logging
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import quote_plus, urlparse

import httpx

from app.config import get_settings
from app.retailers.base import CollectedOffer, CollectionResult, RetailerAdapter
from app.retailers.http_utils import (
    extract_offer_fields,
    fetch_html,
    get_client,
    parse_json_ld_products,
    respect_delay,
    robots_allowed,
)
from app.services.normalise import (
    extract_colour_from_title,
    extract_size_from_title,
    infer_category,
    normalise_brand,
)

logger = logging.getLogger(__name__)
settings = get_settings()

BASE = "https://www.sportsbikeshop.co.uk"
ALGOLIA_HOST = "algolia.sportsbikeshop.co.uk"
ALGOLIA_INDEX = "prod.www_product.UK.en_GB"
SITEMAP_URL = f"{BASE}/sitemap.xml"

# Cached public storefront search config (same values embedded in their frontend).
_ALGOLIA_CFG_CACHE: dict | None = {
    "app_id": "DY23O97A2W",
    "api_key": "0dccc86df55ad63787a617e011ade24b",
    "host": ALGOLIA_HOST,
    "product_index": ALGOLIA_INDEX,
}


class SportsbikeshopAdapter(RetailerAdapter):
    key = "sportsbikeshop"
    name = "Sportsbikeshop"
    supports_live_search = True
    supports_collection = True

    def build_search_url(self, query: str) -> str:
        # Public storefront entry point (client-side Algolia UI)
        return f"{BASE}/?q={quote_plus(query)}"

    def collect(
        self,
        query: str | None = None,
        max_items: int = 30,
        *,
        fast: bool = False,
    ) -> CollectionResult:
        # Honour caller limit; soft ceiling for live/fast jobs.
        max_items = min(max(1, max_items), 50 if fast else settings.collection_max_pages_per_job)
        if query and query.strip():
            return self._live_algolia_search(query.strip(), max_items=max_items, fast=fast)
        if fast:
            return CollectionResult(
                offers=[],
                status="limited",
                message="Fast live search requires a query.",
                search_url=self.build_search_url("helmet"),
            )
        return self._sitemap_collect(max_items=max_items)

    def refresh_url(self, product_url: str) -> CollectedOffer | None:
        if urlparse(product_url).netloc not in {
            "www.sportsbikeshop.co.uk",
            "sportsbikeshop.co.uk",
        }:
            return None
        if not robots_allowed(product_url):
            return None
        html = fetch_html(product_url, delay=max(settings.collection_default_delay_seconds, 4.0))
        if not html:
            return None
        return self._parse_product_page(product_url, html)

    def _live_algolia_search(
        self, query: str, max_items: int, *, fast: bool = False
    ) -> CollectionResult:
        """Query Sportsbikeshop's public storefront Algolia index."""
        cfg = self._load_storefront_algolia_config(fast=fast)
        app_id = cfg["app_id"]
        api_key = cfg["api_key"]
        host = cfg.get("host") or ALGOLIA_HOST
        index_name = cfg.get("product_index") or ALGOLIA_INDEX

        headers = {
            "X-Algolia-Application-Id": app_id,
            "X-Algolia-API-Key": api_key,
            "Content-Type": "application/json",
            "Referer": f"{BASE}/",
            "Origin": BASE,
            "User-Agent": settings.collection_user_agent,
        }
        url = f"https://{host}/1/indexes/{index_name}/query"
        try:
            if not fast:
                respect_delay(host, max(settings.collection_default_delay_seconds, 1.0))
            with httpx.Client(timeout=12.0 if fast else settings.collection_request_timeout, follow_redirects=True) as client:
                response = client.post(
                    url,
                    headers=headers,
                    json={
                        "query": query,
                        "hitsPerPage": max_items,
                        "clickAnalytics": False,
                    },
                )
                response.raise_for_status()
                payload = response.json()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Sportsbikeshop Algolia search failed: %s", exc)
            return CollectionResult(
                offers=[],
                status="temporarily_unavailable",
                message=f"Live Algolia search failed: {exc}",
                search_url=self.build_search_url(query),
            )

        offers: list[CollectedOffer] = []
        for hit in payload.get("hits") or []:
            offer = self._offer_from_algolia_hit(hit)
            if offer:
                offers.append(offer)

        if not offers:
            return CollectionResult(
                offers=[],
                status="limited",
                message=f"Live search returned no priced hits for '{query}'.",
                search_url=self.build_search_url(query),
            )

        return CollectionResult(
            offers=offers,
            status="working",
            message=(
                f"Live Algolia search for '{query}' returned {len(offers)} offers "
                f"(nbHits={payload.get('nbHits')})."
            ),
            search_url=self.build_search_url(query),
        )

    def _load_storefront_algolia_config(self, *, fast: bool = False) -> dict:
        """Use cached public search-only config; optionally refresh from storefront HTML."""
        global _ALGOLIA_CFG_CACHE
        if fast and _ALGOLIA_CFG_CACHE:
            return _ALGOLIA_CFG_CACHE

        html = fetch_html(
            BASE + "/",
            delay=0.3 if fast else max(settings.collection_default_delay_seconds, 2.0),
            max_retries=0 if fast else 3,
            fail_fast=fast,
            timeout=8.0 if fast else None,
        )
        if not html or "window.sbscfg=" not in html:
            return _ALGOLIA_CFG_CACHE or {
                "app_id": "DY23O97A2W",
                "api_key": "0dccc86df55ad63787a617e011ade24b",
                "host": ALGOLIA_HOST,
                "product_index": ALGOLIA_INDEX,
            }

        start = html.index("window.sbscfg=") + len("window.sbscfg=")
        depth = 0
        end = start
        for i, ch in enumerate(html[start:], start=start):
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = i + 1
                    break
        cfg = json.loads(html[start:end])
        alg = cfg.get("algolia") or {}
        client = alg.get("client") or {}
        index = alg.get("index") or {}
        env = index.get("env", "prod")
        territory = index.get("territory", "UK")
        locale = index.get("locale", "en_GB")
        product_index = f"{env}.www_product.{territory}.{locale}"
        _ALGOLIA_CFG_CACHE = {
            "app_id": client.get("app_id") or "DY23O97A2W",
            "api_key": client.get("api_key") or "0dccc86df55ad63787a617e011ade24b",
            "host": client.get("host") or ALGOLIA_HOST,
            "product_index": product_index,
        }
        return _ALGOLIA_CFG_CACHE

    def _offer_from_algolia_hit(self, hit: dict) -> CollectedOffer | None:
        title = hit.get("title") or hit.get("name")
        object_id = str(hit.get("objectID") or "")
        if not title or not object_id:
            return None

        price = None
        display = hit.get("displayPrice") or {}
        raw_price = display.get("gross")
        if raw_price is not None:
            try:
                price = Decimal(str(raw_price))
            except (InvalidOperation, ValueError):
                price = None

        original = None
        if display.get("wasGross") is not None:
            try:
                original = Decimal(str(display["wasGross"]))
            except (InvalidOperation, ValueError):
                original = None

        image = None
        raw_image = hit.get("image")
        if isinstance(raw_image, str):
            image = raw_image
        elif isinstance(raw_image, dict):
            # Storefront Algolia shape: {main, medium, thumbs, hasImage}
            image = (
                raw_image.get("main")
                or raw_image.get("medium")
                or raw_image.get("thumbs")
                or raw_image.get("url")
            )
            if raw_image.get("hasImage") is False:
                image = None
        if not image:
            spins = hit.get("spins") or []
            if isinstance(spins, list) and spins and isinstance(spins[0], dict):
                image = spins[0].get("url") or spins[0].get("main")

        brand = normalise_brand(hit.get("brand"))
        category = hit.get("productType") or infer_category(title)
        product_url = f"{BASE}/motorcycle_parts/content_prod/{object_id}"

        return CollectedOffer(
            external_id=object_id,
            title=title,
            product_url=product_url,
            currency="GBP",
            price=price,
            brand=brand,
            model=None,
            category=category if isinstance(category, str) else infer_category(title),
            size=extract_size_from_title(title),
            colour=extract_colour_from_title(title),
            condition="new",
            sku=object_id,
            gtin=str(hit["gtin"]) if hit.get("gtin") else None,
            mpn=hit.get("mpn"),
            image_url=image,
            original_price=original,
            shipping_cost=None,
            shipping_known=False,
            in_stock=True if hit.get("inStock") is None else bool(hit.get("inStock")),
            is_clearance=bool(display.get("clear10") or hit.get("isClearance")),
            raw={"source": "algolia", "objectID": object_id},
        )

    def _sitemap_collect(self, max_items: int) -> CollectionResult:
        try:
            urls = self._discover_product_urls(limit=max_items * 2)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Sportsbikeshop sitemap discovery failed")
            return CollectionResult(
                offers=[],
                status="temporarily_unavailable",
                message=f"Sitemap discovery failed: {exc}",
                search_url=self.build_search_url("helmet"),
            )

        offers: list[CollectedOffer] = []
        errors = 0
        scanned = 0
        for url in urls:
            if len(offers) >= max_items:
                break
            if not robots_allowed(url):
                continue
            html = fetch_html(url, delay=max(settings.collection_default_delay_seconds, 4.0))
            scanned += 1
            if not html:
                errors += 1
                continue
            offer = self._parse_product_page(url, html)
            if offer is None:
                errors += 1
                continue
            offers.append(offer)

        if offers:
            return CollectionResult(
                offers=offers,
                status="working",
                message=f"Sitemap collect: {len(offers)} offers from {scanned} pages.",
                search_url=self.build_search_url("helmet"),
            )
        return CollectionResult(
            offers=[],
            status="limited",
            message=f"Sitemap collect scanned {scanned} pages with no offers.",
            search_url=self.build_search_url("helmet"),
        )

    def _discover_product_urls(self, limit: int) -> list[str]:
        import xml.etree.ElementTree as ET

        if not robots_allowed(SITEMAP_URL):
            raise RuntimeError("robots.txt disallows sitemap access")
        host = urlparse(SITEMAP_URL).netloc
        respect_delay(host, settings.collection_default_delay_seconds)
        with get_client() as client:
            response = client.get(SITEMAP_URL)
            response.raise_for_status()
            root = ET.fromstring(response.content)
        ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        product_urls: list[str] = []
        for loc in root.findall("sm:url/sm:loc", ns):
            u = loc.text or ""
            if "/motorcycle_parts/content_prod/" not in u:
                continue
            if not u.startswith(BASE):
                continue
            product_urls.append(u)
            if len(product_urls) >= limit:
                break
        return product_urls

    def _parse_product_page(self, url: str, html: str) -> CollectedOffer | None:
        products = parse_json_ld_products(html)
        if not products:
            return None
        fields = extract_offer_fields(products[0])
        title = fields.get("name")
        if not title:
            return None
        price = None
        raw_price = fields.get("price")
        if raw_price is not None:
            try:
                price = Decimal(str(raw_price))
            except (InvalidOperation, ValueError):
                price = None
        brand = normalise_brand(fields.get("brand"))
        return CollectedOffer(
            external_id=str(fields.get("sku") or url),
            title=title,
            product_url=fields.get("url") or url,
            currency=str(fields.get("currency") or "GBP"),
            price=price,
            brand=brand,
            model=None,
            category=infer_category(title),
            size=extract_size_from_title(title),
            colour=extract_colour_from_title(title),
            condition="new",
            sku=fields.get("sku"),
            gtin=str(fields["gtin"]) if fields.get("gtin") else None,
            mpn=fields.get("mpn"),
            image_url=fields.get("image"),
            shipping_cost=None,
            shipping_known=False,
            in_stock=fields.get("in_stock"),
            raw={"source": "json-ld", "url": url},
        )
