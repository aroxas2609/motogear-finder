"""Diagnose why many Sportsbikeshop product pages fail during collection."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.retailers.sportsbikeshop import SportsbikeshopAdapter
from app.retailers.http_utils import fetch_html, parse_json_ld_products, robots_allowed

adapter = SportsbikeshopAdapter()
urls = adapter._discover_product_urls(limit=15)
print(f"discovered {len(urls)}")
for i, url in enumerate(urls):
    allowed = robots_allowed(url)
    html = fetch_html(url, delay=1.5)
    if html is None:
        print(f"{i}: FAIL fetch {url}")
        continue
    products = parse_json_ld_products(html)
    if not products:
        print(f"{i}: FAIL jsonld ({len(html)} bytes) {url}")
        continue
    name = products[0].get("name")
    offers = products[0].get("offers")
    print(f"{i}: OK {name} offers={type(offers).__name__} {url}")
