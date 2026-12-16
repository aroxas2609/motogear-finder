"""Shared HTTP helpers for permitted retailer collection."""

from __future__ import annotations

import logging
import time
from typing import Any
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

_robot_cache: dict[str, RobotFileParser] = {}
_last_request_at: dict[str, float] = {}


def get_client() -> httpx.Client:
    return httpx.Client(
        timeout=settings.collection_request_timeout,
        headers={
            "User-Agent": settings.collection_user_agent,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-AU,en;q=0.9",
        },
        follow_redirects=True,
    )


def respect_delay(host: str, delay: float) -> None:
    now = time.monotonic()
    last = _last_request_at.get(host, 0.0)
    wait = delay - (now - last)
    if wait > 0:
        time.sleep(wait)
    _last_request_at[host] = time.monotonic()


def robots_allowed(url: str, user_agent: str | None = None) -> bool:
    parsed = urlparse(url)
    base = f"{parsed.scheme}://{parsed.netloc}"
    ua = user_agent or settings.collection_user_agent
    if base not in _robot_cache:
        rp = RobotFileParser()
        robots_url = urljoin(base, "/robots.txt")
        try:
            with get_client() as client:
                response = client.get(robots_url)
                if response.status_code >= 400:
                    # If robots.txt missing, be conservative for unknown hosts: allow fetch
                    # but callers should still avoid disallowed patterns they know about.
                    rp.parse([])
                else:
                    rp.parse(response.text.splitlines())
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not fetch robots.txt for %s: %s", base, exc)
            rp.parse([])
        _robot_cache[base] = rp
    return _robot_cache[base].can_fetch(ua, url)


def fetch_html(
    url: str,
    delay: float = 2.0,
    max_retries: int = 3,
    *,
    fail_fast: bool = False,
    timeout: float | None = None,
) -> str | None:
    if not robots_allowed(url):
        logger.info("robots.txt disallows %s", url)
        return None
    host = urlparse(url).netloc
    request_timeout = timeout if timeout is not None else settings.collection_request_timeout
    retries = 0 if fail_fast else max_retries
    for attempt in range(retries + 1):
        respect_delay(host, 0.2 if fail_fast else (delay if attempt == 0 else delay))
        try:
            with httpx.Client(
                timeout=request_timeout,
                headers={
                    "User-Agent": settings.collection_user_agent,
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                    "Accept-Language": "en-AU,en;q=0.9",
                },
                follow_redirects=True,
            ) as client:
                response = client.get(url)
                if response.status_code in {401, 403, 429}:
                    # Live search must not stall on bot blocks / rate limits.
                    if fail_fast or response.status_code in {401, 403}:
                        logger.warning(
                            "HTTP %s for %s — failing fast",
                            response.status_code,
                            url,
                        )
                        return None
                    retry_after = response.headers.get("Retry-After")
                    wait = float(retry_after) if retry_after and retry_after.isdigit() else min(
                        20.0, delay * (2**attempt) + 3.0
                    )
                    logger.warning(
                        "HTTP 429 for %s — waiting %.1fs (attempt %s/%s)",
                        url,
                        wait,
                        attempt + 1,
                        retries + 1,
                    )
                    time.sleep(wait)
                    _last_request_at[host] = time.monotonic()
                    continue
                if response.status_code >= 400:
                    logger.warning("HTTP %s for %s", response.status_code, url)
                    return None
                return response.text
        except Exception as exc:  # noqa: BLE001
            logger.warning("Fetch failed for %s: %s", url, exc)
            if attempt >= retries:
                return None
            time.sleep(delay * (attempt + 1))
    return None


def parse_json_ld_products(html: str) -> list[dict[str, Any]]:
    soup = BeautifulSoup(html, "lxml")
    products: list[dict[str, Any]] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        raw = script.string or script.get_text() or ""
        raw = raw.strip()
        if not raw:
            continue
        try:
            import json

            data = json.loads(raw)
        except Exception:  # noqa: BLE001
            continue
        items = data if isinstance(data, list) else [data]
        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get("@type") == "Product":
                products.append(item)
            elif item.get("@graph"):
                for node in item["@graph"]:
                    if isinstance(node, dict) and node.get("@type") == "Product":
                        products.append(node)
    return products


def extract_offer_fields(product: dict[str, Any]) -> dict[str, Any]:
    offers = product.get("offers") or {}
    if isinstance(offers, list) and offers:
        offers = offers[0]
    if not isinstance(offers, dict):
        offers = {}

    price = offers.get("price") or product.get("price")
    currency = offers.get("priceCurrency") or product.get("priceCurrency") or "AUD"
    availability = str(offers.get("availability") or "")
    in_stock = None
    if "InStock" in availability:
        in_stock = True
    elif "OutOfStock" in availability:
        in_stock = False

    image = product.get("image")
    if isinstance(image, list) and image:
        image = image[0]
    if isinstance(image, dict):
        image = image.get("url")

    brand = product.get("brand")
    if isinstance(brand, dict):
        brand = brand.get("name")

    return {
        "name": product.get("name"),
        "sku": product.get("sku"),
        "gtin": product.get("gtin") or product.get("gtin13") or product.get("ean"),
        "mpn": product.get("mpn"),
        "brand": brand,
        "image": image,
        "description": product.get("description"),
        "url": offers.get("url") or product.get("url"),
        "price": price,
        "currency": currency,
        "in_stock": in_stock,
    }
