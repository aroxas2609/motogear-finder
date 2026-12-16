from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bs4 import BeautifulSoup

html = Path("data/sbs_home_q.html").read_text(encoding="utf-8")
soup = BeautifulSoup(html, "lxml")

# Try to find product cards
cards = soup.select("[class*='product'], article, li")
print("candidate nodes", len(cards))

seen = set()
results = []
for a in soup.select("a[href*='content_prod']"):
    href = a.get("href", "").split("#")[0]
    if not href or href in seen:
        continue
    seen.add(href)
    # climb for a card-ish container
    node = a
    text = ""
    price = None
    for _ in range(6):
        if node is None:
            break
        text = node.get_text(" ", strip=True)
        m = re.search(r"£\s*([0-9]+(?:\.[0-9]{2})?)", text)
        if m:
            price = m.group(1)
            break
        node = node.parent
    title = a.get_text(" ", strip=True) or text[:80]
    if title and len(title) > 2:
        results.append((title[:100], price, href))

print("unique products", len(results))
for row in results[:12]:
    print(row)
