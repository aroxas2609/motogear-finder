from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bs4 import BeautifulSoup

from app.retailers.http_utils import fetch_html

for slug, url in [
    ("mxstore", "https://www.mxstore.com.au/search?q=shoei+nxr2"),
    ("motoheaven", "https://www.motoheaven.com.au/search?q=shoei+nxr2"),
]:
    html = fetch_html(url, delay=4.0)
    if not html:
        print(slug, "fail")
        continue
    Path(f"data/{slug}_search.html").write_text(html, encoding="utf-8")
    soup = BeautifulSoup(html, "lxml")
    print("\n", slug, "len", len(html))

    # Shopify often embeds product JSON
    for script in soup.select('script[type="application/json"], script[type="application/ld+json"]'):
        raw = (script.string or script.get_text() or "")[:200]
        if "product" in raw.lower() or "offers" in raw.lower() or "price" in raw.lower():
            print("script sample", script.get("type"), raw.replace("\n", " ")[:160])

    # product cards
    for sel in [
        "product-card",
        "[data-product-id]",
        ".product-item",
        ".product-card",
        ".grid-product",
        ".card-product",
        "a.full-unstyled-link",
        ".product-grid-item",
    ]:
        els = soup.select(sel)
        if els:
            print("sel", sel, len(els))
            print(" sample", els[0].get_text(" ", strip=True)[:120])

    # Shopify Analytics / meta
    metas = re.findall(r'"product"\s*:\s*\{', html)
    print("product object blobs", len(metas))
    # look for /products/ links
    prod_links = list(dict.fromkeys(re.findall(r'href="([^"]+/products/[^"#?]+)', html)))
    print("/products/ links", len(prod_links), prod_links[:5])
