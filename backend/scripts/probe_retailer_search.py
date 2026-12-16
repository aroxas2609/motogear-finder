from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import quote_plus, urljoin

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bs4 import BeautifulSoup

from app.retailers.http_utils import fetch_html, parse_json_ld_products, robots_allowed

targets = [
    ("mcas", "https://www.mcas.com.au/search?q={q}"),
    ("mxstore", "https://www.mxstore.com.au/search?q={q}"),
    ("bikebiz", "https://www.bikebiz.com.au/search?q={q}"),
    ("motoheaven", "https://www.motoheaven.com.au/search?q={q}"),
    ("motocard", "https://www.motocard.com/en/search?q={q}"),
]

q = "shoei nxr2"
for slug, tmpl in targets:
    url = tmpl.format(q=quote_plus(q))
    print("\n===", slug, url, "robots", robots_allowed(url))
    html = fetch_html(url, delay=3.0)
    if not html:
        print("fetch failed")
        continue
    print("html", len(html))
    soup = BeautifulSoup(html, "lxml")
    print("title", (soup.title.string or "")[:80] if soup.title else None)
    ld = parse_json_ld_products(html)
    print("jsonld products", len(ld))
    # product-ish anchors
    anchors = []
    for a in soup.select("a[href]"):
        href = a.get("href") or ""
        text = a.get_text(" ", strip=True)
        if not href or len(text) < 8:
            continue
        if any(x in href.lower() for x in ("product", "helmet", "shoei", "/p/", "/products/")):
            anchors.append((text[:70], urljoin(url, href)))
    # dedupe
    seen = set()
    uniq = []
    for t, h in anchors:
        if h in seen:
            continue
        seen.add(h)
        uniq.append((t, h))
    print("candidate links", len(uniq))
    for row in uniq[:5]:
        print(" ", row)
    # prices on page
    prices = re.findall(r"(?:AU\$|\$|£|€)\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?)", html)
    print("price-like", prices[:8])
