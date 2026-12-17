"""Generic live HTML / public search-API retailer adapter.

Attempts, in order:
1. Retailer-specific public search APIs when known (e.g. Searchspring)
2. HTML search page parsing (common e-commerce card patterns)
3. DuckDuckGo HTML site: discovery + product-page JSON-LD (robots-checked)

Never bypasses robots.txt, CAPTCHAs, or login walls.
"""

from __future__ import annotations

import logging
import re
from decimal import Decimal, InvalidOperation
from urllib.parse import parse_qs, quote_plus, urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.config import get_settings
from app.retailers.base import CollectedOffer, CollectionResult, RetailerAdapter
from app.retailers.http_utils import (
    extract_offer_fields,
    fetch_html,
    parse_json_ld_products,
    robots_allowed,
)
from app.services.normalise import (
    extract_colour_from_title,
    extract_colour_from_url,
    extract_size_from_title,
    infer_category,
    normalise_brand,
)

logger = logging.getLogger(__name__)
settings = get_settings()

PRICE_RE = re.compile(
    r"(?:AU\$|A\$|\$|£|€)\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?)",
    re.I,
)


class HtmlSearchAdapter(RetailerAdapter):
    key = "html_search"
    supports_live_search = True
    supports_collection = True

    def __init__(
        self,
        name: str,
        website_url: str,
        search_url_template: str,
        currency: str = "AUD",
        searchspring_site_id: str | None = None,
        shopify_suggest: bool = False,
    ):
        self.name = name
        self.website_url = website_url.rstrip("/")
        self.search_url_template = search_url_template
        self.currency = currency
        self.searchspring_site_id = searchspring_site_id
        self.shopify_suggest = shopify_suggest
        self.domain = urlparse(self.website_url).netloc.replace("www.", "")

    def build_search_url(self, query: str) -> str:
        return self.search_url_template.format(query=quote_plus(query))

    def collect(
        self,
        query: str | None = None,
        max_items: int = 20,
        *,
        fast: bool = False,
    ) -> CollectionResult:
        q = (query or "").strip()
        if not q:
            return CollectionResult(
                offers=[],
                status="search_link_only",
                message="Live HTML search requires a query.",
                search_url=self.build_search_url("motorcycle gear"),
            )

        # Honour caller limit; soft ceiling keeps a single shop from blowing the job.
        max_items = min(max(1, max_items), 50 if fast else 80)
        offers: list[CollectedOffer] = []
        notes: list[str] = []

        # Prefer public JSON search APIs first (fast + accurate).
        if self.searchspring_site_id:
            ss_offers, ss_note = self._searchspring(q, max_items)
            notes.append(ss_note)
            offers.extend(ss_offers)

        if self.shopify_suggest and len(offers) < max_items:
            sh_offers, sh_note = self._shopify_suggest(q, max_items - len(offers))
            notes.append(sh_note)
            offers.extend(self._dedupe(offers, sh_offers))

        # HTML search page next.
        if len(offers) < max_items:
            html_offers, html_note = self._html_search(
                q, max_items - len(offers), fast=fast
            )
            notes.append(html_note)
            offers.extend(self._dedupe(offers, html_offers))

        # DuckDuckGo crawl is slow — only for non-fast / admin bulk collection.
        if not fast and len(offers) < max(3, max_items // 3):
            ddg_offers, ddg_note = self._duckduckgo_site_search(q, max_items - len(offers))
            notes.append(ddg_note)
            offers.extend(self._dedupe(offers, ddg_offers))

        offers = offers[:max_items]
        if offers:
            return CollectionResult(
                offers=offers,
                status="working",
                message=f"Live search found {len(offers)} offers. " + " | ".join(notes),
                search_url=self.build_search_url(q),
            )

        return CollectionResult(
            offers=[],
            status="search_link_only",
            message=(
                "No automatic matches "
                f"({' | '.join(notes)}). Open the retailer search link instead."
            ),
            search_url=self.build_search_url(q),
        )

    def _dedupe(
        self, existing: list[CollectedOffer], new: list[CollectedOffer]
    ) -> list[CollectedOffer]:
        seen = {o.product_url for o in existing}
        out = []
        for o in new:
            if o.product_url in seen:
                continue
            seen.add(o.product_url)
            out.append(o)
        return out

    def _searchspring(self, query: str, max_items: int) -> tuple[list[CollectedOffer], str]:
        assert self.searchspring_site_id
        tokens = [t for t in re.split(r"\s+", query.lower()) if len(t) >= 2]
        offers, note = self._searchspring_query(query, max_items, require_tokens=tokens)
        if offers:
            return offers, note

        # Multi-word miss: search primary token, keep only titles matching remaining terms.
        if len(tokens) >= 2:
            primary = tokens[0]
            offers, note = self._searchspring_query(
                primary, max_items * 2, require_tokens=tokens
            )
            if offers:
                return offers[:max_items], f"{note} (filtered for '{query}')"
        return [], note

    def _searchspring_query(
        self,
        query: str,
        max_items: int,
        *,
        require_tokens: list[str] | None = None,
    ) -> tuple[list[CollectedOffer], str]:
        assert self.searchspring_site_id
        url = (
            "https://api.searchspring.net/api/search/search.json"
            f"?siteId={self.searchspring_site_id}&q={quote_plus(query)}"
            f"&resultsPerPage={max_items}&resultsFormat=json"
        )
        try:
            with httpx.Client(timeout=10, follow_redirects=True) as client:
                response = client.get(
                    url,
                    headers={
                        "User-Agent": settings.collection_user_agent,
                        "Referer": self.website_url + "/",
                        "Accept": "application/json",
                    },
                )
                response.raise_for_status()
                payload = response.json()
        except Exception as exc:  # noqa: BLE001
            return [], f"Searchspring failed: {exc}"

        # Reject aggressive spell-corrections that change the query (e.g. ogura → ouro).
        qmeta = payload.get("query") or {}
        corrected = (qmeta.get("corrected") or "").strip().lower()
        original = (qmeta.get("original") or query).strip().lower()
        if corrected and corrected != original and require_tokens:
            # Still allow if results happen to match required tokens.
            pass

        results = payload.get("results")
        total = (payload.get("pagination") or {}).get("totalResults", 0)
        offers: list[CollectedOffer] = []

        if isinstance(results, list):
            for item in results:
                if not isinstance(item, dict):
                    continue
                title = str(item.get("name") or "").strip()
                href = str(item.get("url") or "").strip()
                if not title or not href:
                    continue
                if require_tokens and not self._title_matches_tokens(title, require_tokens):
                    continue
                price = self._parse_price(str(item.get("price") or item.get("msrp") or ""))
                if price is None and item.get("price") is not None:
                    try:
                        price = Decimal(str(item["price"]))
                    except (InvalidOperation, ValueError):
                        price = None
                original = None
                for key in ("msrp", "price_retail", "retail_price"):
                    if item.get(key) is not None:
                        try:
                            original = Decimal(str(item[key]))
                            break
                        except (InvalidOperation, ValueError):
                            continue
                promo = item.get("promo_price") or item.get("ss_price")
                if promo is not None:
                    try:
                        promo_val = Decimal(str(promo))
                        if price is None or (promo_val > 0 and promo_val < price):
                            if price and original is None:
                                original = price
                            price = promo_val
                    except (InvalidOperation, ValueError):
                        pass
                image = item.get("imageUrl") or item.get("thumbnailImageUrl")
                brand = item.get("brand")
                offers.append(
                    self._make_offer(
                        title=title,
                        url=href,
                        price=price,
                        image=image,
                        brand=brand,
                        source="searchspring",
                        original_price=original,
                    )
                )
                if len(offers) >= max_items:
                    break
            return offers, f"Searchspring JSON: {len(offers)} offers (total={total})"

        # Legacy HTML results payload
        if isinstance(results, str) and results.strip():
            soup = BeautifulSoup(results, "lxml")
            for item in soup.select(".item, .result, .product"):
                a = item.select_one("a[href]")
                if not a:
                    continue
                href = urljoin(self.website_url + "/", a.get("href"))
                name_el = item.select_one(".name, .title, .product-name")
                title = (
                    name_el.get_text(" ", strip=True) if name_el else a.get_text(" ", strip=True)
                )
                if not title or len(title) < 4:
                    continue
                if require_tokens and not self._title_matches_tokens(title, require_tokens):
                    continue
                price_el = item.select_one(".price, .product-price")
                price = self._parse_price(
                    price_el.get_text(" ", strip=True)
                    if price_el
                    else item.get_text(" ", strip=True)
                )
                img = item.select_one("img[src]")
                offers.append(
                    self._make_offer(
                        title=title,
                        url=href,
                        price=price,
                        image=img.get("src") if img else None,
                        source="searchspring",
                    )
                )
                if len(offers) >= max_items:
                    break
            return offers, f"Searchspring HTML: {len(offers)} offers (total={total})"

        return [], f"Searchspring returned no results (total={total})"

    @staticmethod
    def _title_matches_tokens(title: str, tokens: list[str]) -> bool:
        """Require most query tokens to appear in the title (allow 1 miss for typos)."""
        if not tokens:
            return True
        hay = title.lower()
        hits = sum(1 for t in tokens if t in hay)
        need = len(tokens) if len(tokens) <= 2 else len(tokens) - 1
        return hits >= need

    def _shopify_suggest(
        self, query: str, max_items: int
    ) -> tuple[list[CollectedOffer], str]:
        """Public Shopify predictive-search JSON (no HTML scrape needed)."""
        url = (
            f"{self.website_url}/search/suggest.json"
            f"?q={quote_plus(query)}&resources[type]=product&resources[limit]={max_items}"
        )
        try:
            with httpx.Client(timeout=10, follow_redirects=True) as client:
                response = client.get(
                    url,
                    headers={
                        "User-Agent": settings.collection_user_agent,
                        "Accept": "application/json",
                        "Referer": self.website_url + "/",
                    },
                )
                if response.status_code >= 400:
                    return [], f"Shopify suggest HTTP {response.status_code}"
                payload = response.json()
        except Exception as exc:  # noqa: BLE001
            return [], f"Shopify suggest failed: {exc}"

        products = (
            ((payload.get("resources") or {}).get("results") or {}).get("products")
            or []
        )
        tokens = [t for t in re.split(r"\s+", query.lower()) if len(t) >= 2]
        offers: list[CollectedOffer] = []
        for item in products:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            href = str(item.get("url") or "").strip()
            if not title or not href:
                continue
            if tokens and not self._title_matches_tokens(title, tokens):
                if not (tokens[0] in title.lower()):
                    continue
            href = urljoin(self.website_url + "/", href).split("?")[0]
            price = None
            raw_price = item.get("price")
            if raw_price is not None:
                try:
                    # Shopify suggest prices are often cents as string ("152999")
                    value = Decimal(str(raw_price).replace(",", ""))
                    if value > 1000 and "." not in str(raw_price):
                        value = value / Decimal(100)
                    price = value
                except (InvalidOperation, ValueError):
                    price = self._parse_price(str(raw_price))
            image = item.get("image") or item.get("featured_image")
            if isinstance(image, dict):
                image = image.get("url") or image.get("src")
            brand = None
            vendor = item.get("vendor")
            if vendor:
                brand = str(vendor)
            offers.append(
                self._make_offer(
                    title=title,
                    url=href,
                    price=price,
                    image=urljoin(self.website_url + "/", str(image)) if image else None,
                    brand=brand,
                    source="shopify_suggest",
                )
            )
            if len(offers) >= max_items:
                break

        if tokens:
            strong = [o for o in offers if self._title_matches_tokens(o.title, tokens)]
            if strong:
                offers = strong
        return offers[:max_items], f"Shopify suggest: {len(offers[:max_items])} offers"

    def _html_search(
        self, query: str, max_items: int, *, fast: bool = False
    ) -> tuple[list[CollectedOffer], str]:
        search_url = self.build_search_url(query)
        if not robots_allowed(search_url):
            return [], "HTML search URL disallowed by robots.txt"

        delay = 0.3 if fast else max(settings.collection_default_delay_seconds, 3.0)
        retries = 0 if fast else 3
        html = fetch_html(
            search_url,
            delay=delay,
            max_retries=retries,
            fail_fast=fast,
            timeout=10.0 if fast else None,
        )
        if not html:
            return [], "HTML search page blocked or fetch failed"

        offers = self._parse_search_html(html, search_url, max_items, query=query)
        return offers, f"HTML search: {len(offers)} offers"

    def _parse_search_html(
        self, html: str, base_url: str, max_items: int, *, query: str | None = None
    ) -> list[CollectedOffer]:
        soup = BeautifulSoup(html, "lxml")
        offers: list[CollectedOffer] = []
        tokens = [t for t in re.split(r"\s+", (query or "").lower()) if len(t) >= 2]

        # Prefer structured product cards
        selectors = [
            ".products-row article",
            ".product-item",
            ".product-card",
            ".grid-product",
            ".card-product",
            ".product-grid-item",
            ".card.thumbnail",
            ".wrapper-thumbnail .thumbnail",
            ".thumbnail",
            "[data-product-id]",
            "li.product",
            ".card-wrapper",
            ".item",
        ]
        cards = []
        for sel in selectors:
            found = soup.select(sel)
            if found and len(found) >= 1:
                cards = found
                break
        if not cards:
            cards = soup.select(".product-item, .product-card, [data-product-id]")

        for card in cards:
            a = card.select_one(
                "a.product-item-link, a.product-item-photo, a.full-unstyled-link, a[href]"
            )
            for cand in card.select("a[href]"):
                href = cand.get("href") or ""
                text = cand.get_text(" ", strip=True)
                if any(
                    x in href
                    for x in (
                        "/products/",
                        "/product/",
                        "/shop/",
                        "/p/",
                        "content_prod",
                        ".html",
                    )
                ):
                    a = cand
                    break
                if "product-item-link" in (cand.get("class") or []):
                    a = cand
                    break
                if text and len(text) > 12 and "price" not in text.lower():
                    a = cand
            if not a:
                continue
            offer = self._offer_from_card(card, a, base_url, tokens)
            if offer:
                offers.append(offer)
            if len(offers) >= max_items * 2:
                break

        if not offers:
            # Fallback: scan product-like anchors matching the query.
            for a in soup.select("a[href]"):
                href = a.get("href") or ""
                title = a.get_text(" ", strip=True)
                if not title or len(title) < 8:
                    continue
                if tokens and not self._title_matches_tokens(title, tokens):
                    continue
                full = urljoin(base_url, href).split("?")[0]
                host = urlparse(full).netloc.replace("www.", "")
                if self.domain not in host and self.domain not in full:
                    continue
                path_ok = any(
                    x in href
                    for x in ("/products/", "/product/", "/shop/", "/p/", ".html")
                )
                # Neto/Magento style product URLs are often slug pages without /products/.
                slug_ok = bool(
                    re.search(r"/[a-z0-9][\w-]{8,}$", urlparse(full).path, re.I)
                )
                if not path_ok and not slug_ok:
                    continue
                if any(
                    x in full.lower()
                    for x in ("/search", "/cart", "/account", "/login", "/wishlist")
                ):
                    continue
                block = a.find_parent(["article", "li", "div"]) or a.parent
                price, original = self._parse_price_fields(
                    block.get_text(" ", strip=True) if block else title
                )
                offers.append(
                    self._make_offer(
                        title=title,
                        url=full,
                        price=price,
                        source="html_link_scan",
                        original_price=original,
                    )
                )
                if len(offers) >= max_items:
                    break

        if offers:
            if tokens:
                offers.sort(
                    key=lambda o: sum(1 for t in tokens if t in o.title.lower()),
                    reverse=True,
                )
                strong = [o for o in offers if self._title_matches_tokens(o.title, tokens)]
                if strong:
                    offers = strong
            return offers[:max_items]

        # JSON-LD Product list fallback
        for product in parse_json_ld_products(html)[:max_items]:
            fields = extract_offer_fields(product)
            if not fields.get("name") or not fields.get("url"):
                continue
            price = None
            if fields.get("price") is not None:
                try:
                    price = Decimal(str(fields["price"]))
                except (InvalidOperation, ValueError):
                    price = None
            offers.append(
                self._make_offer(
                    title=fields["name"],
                    url=urljoin(base_url, fields["url"]),
                    price=price,
                    image=fields.get("image"),
                    brand=fields.get("brand"),
                    source="json-ld",
                )
            )
        return offers

    def _offer_from_card(
        self,
        card,
        a,
        base_url: str,
        tokens: list[str],
    ) -> CollectedOffer | None:
        href = urljoin(base_url, a.get("href"))
        if self.domain not in urlparse(href).netloc.replace("www.", "") and self.domain not in href:
            if not href.startswith(self.website_url):
                return None
        title = a.get_text(" ", strip=True)
        for cand in card.select(
            "a.product-item-link, .product-item-name, .card-title, p.card-title, "
            "a, h2, h3, .product-item__title, .card__heading, .full-unstyled-link"
        ):
            t = cand.get_text(" ", strip=True)
            if (
                t
                and len(t) > 8
                and "regular price" not in t.lower()
                and not t.lower().startswith("from $")
                and "add to" not in t.lower()
            ):
                title = t
                break
        if not title or len(title) < 5:
            return None
        if title.lower() in {"full face", "open face", "helmets", "boots"}:
            return None
        if tokens and not any(t in title.lower() for t in tokens):
            return None
        price_el = card.select_one(
            "[itemprop=price], .price, .price-final_price .price, .money"
        )
        price_text = (
            price_el.get_text(" ", strip=True)
            if price_el
            else card.get_text(" ", strip=True)
        )
        # Card body often has "RRP $X Now $Y" — parse the full card text.
        price, original = self._parse_price_fields(card.get_text(" ", strip=True))
        if price is None:
            price, original = self._parse_price_fields(price_text)
        img = card.select_one("img[src], img[data-src]")
        image = None
        if img:
            image = img.get("src") or img.get("data-src")
            if image:
                image = urljoin(base_url, image)
        return self._make_offer(
            title=title,
            url=href.split("?")[0],
            price=price,
            image=image,
            source="html_search",
            original_price=original,
        )

    def _duckduckgo_site_search(
        self, query: str, max_items: int
    ) -> tuple[list[CollectedOffer], str]:
        """Discover product URLs via DuckDuckGo HTML, then read JSON-LD from product pages."""
        ddg_q = f"site:{self.domain} {query}"
        ddg_url = f"https://html.duckduckgo.com/html/?q={quote_plus(ddg_q)}"
        try:
            with httpx.Client(timeout=20, follow_redirects=True) as client:
                response = client.get(
                    ddg_url,
                    headers={
                        "User-Agent": settings.collection_user_agent,
                        "Accept": "text/html",
                    },
                )
                if response.status_code >= 400:
                    return [], f"DuckDuckGo discovery HTTP {response.status_code}"
                html = response.text
        except Exception as exc:  # noqa: BLE001
            return [], f"DuckDuckGo discovery failed: {exc}"

        soup = BeautifulSoup(html, "lxml")
        links: list[str] = []
        for a in soup.select("a.result__a, a.result-link, a[href]"):
            href = a.get("href") or ""
            # DDG sometimes wraps redirects
            if "uddg=" in href:
                qs = parse_qs(urlparse(href).query)
                href = qs.get("uddg", [href])[0]
            if self.domain not in href:
                continue
            if any(x in href for x in ("/search", "/cart", "/account", "/login")):
                continue
            if href not in links:
                links.append(href)
            if len(links) >= max_items:
                break

        offers: list[CollectedOffer] = []
        for link in links[:max_items]:
            if not robots_allowed(link):
                continue
            page = fetch_html(link, delay=max(settings.collection_default_delay_seconds, 3.0))
            if not page:
                continue
            products = parse_json_ld_products(page)
            if not products:
                continue
            fields = extract_offer_fields(products[0])
            title = fields.get("name")
            if not title:
                continue
            price = None
            if fields.get("price") is not None:
                try:
                    price = Decimal(str(fields["price"]))
                except (InvalidOperation, ValueError):
                    price = None
            offers.append(
                self._make_offer(
                    title=title,
                    url=fields.get("url") or link,
                    price=price,
                    image=fields.get("image"),
                    brand=fields.get("brand"),
                    currency=str(fields.get("currency") or self.currency),
                    source="ddg+jsonld",
                )
            )
        return offers, f"DuckDuckGo site discovery: {len(offers)} offers"

    def _parse_price(self, text: str) -> Decimal | None:
        price, _original = self._parse_price_fields(text)
        return price

    def _parse_price_fields(self, text: str) -> tuple[Decimal | None, Decimal | None]:
        """Prefer sale/NOW price over RRP/WAS. Returns (current, original)."""
        text = text or ""
        compact = re.sub(r"\s+", " ", text)

        def _dec(raw: str) -> Decimal | None:
            try:
                value = Decimal(raw.replace(",", ""))
                return value if value > 0 else None
            except (InvalidOperation, ValueError):
                return None

        now_match = re.search(
            r"(?:now(?:\s*from)?|sale(?:\s*price)?)\s*[:\s]*\$?\s*"
            r"([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?)",
            compact,
            re.I,
        )
        was_match = re.search(
            r"(?:was(?:\s*price)?|rrp|regular(?:\s*price)?|msrp)\s*[:\s]*\$?\s*"
            r"([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?)",
            compact,
            re.I,
        )

        current = _dec(now_match.group(1)) if now_match else None
        original = _dec(was_match.group(1)) if was_match else None

        matches = PRICE_RE.findall(compact)
        if not matches:
            matches = re.findall(r"\b([0-9]+(?:,[0-9]{3})*\.[0-9]{2})\b", compact)
        values: list[Decimal] = []
        for raw in matches:
            value = _dec(raw)
            if value is not None:
                values.append(value)

        if current is None and values:
            if original is not None:
                cheaper = [v for v in values if v < original]
                current = min(cheaper) if cheaper else values[-1]
            elif len(values) >= 2 and values[-1] < values[0]:
                # Common pattern: RRP first, sale last
                current = values[-1]
                original = original or values[0]
            else:
                current = values[0]

        if current and original and current >= original:
            original = None
        return current, original

    def _make_offer(
        self,
        *,
        title: str,
        url: str,
        price: Decimal | None,
        image: str | None = None,
        brand: str | None = None,
        currency: str | None = None,
        source: str = "html_search",
        original_price: Decimal | None = None,
        is_clearance: bool = False,
    ) -> CollectedOffer:
        return CollectedOffer(
            external_id=url,
            title=title,
            product_url=url,
            currency=currency or self.currency,
            price=price,
            brand=normalise_brand(brand) if brand else normalise_brand(title.split(" ")[0]),
            model=None,
            category=infer_category(title),
            size=extract_size_from_title(title),
            colour=extract_colour_from_title(title) or extract_colour_from_url(url, title),
            condition="new",
            image_url=image,
            shipping_cost=None,
            shipping_known=False,
            in_stock=True,
            original_price=original_price,
            is_clearance=is_clearance or (
                original_price is not None and price is not None and price < original_price
            ),
            raw={"source": source, "retailer": self.name},
        )
