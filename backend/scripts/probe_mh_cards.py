from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bs4 import BeautifulSoup

html = Path("data/motoheaven_search.html").read_text(encoding="utf-8")
soup = BeautifulSoup(html, "lxml")
for item in soup.select(".product-item")[:8]:
    a = item.select_one("a[href]")
    href = urljoin("https://www.motoheaven.com.au/", a.get("href")) if a else None
    text = item.get_text(" ", strip=True)
    prices = re.findall(r"\$\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?)", text)
    title = None
    for cand in item.select("a, .product-item__title, .card__heading, h3, h2"):
        t = cand.get_text(" ", strip=True)
        if t and len(t) > 10 and "Regular price" not in t and not t.startswith("from"):
            title = t
            break
    print("---")
    print("title", title)
    print("href", href)
    print("prices", prices[:4])
    print("text", text[:160])

# mxstore
html2 = Path("data/mxstore_search.html").read_text(encoding="utf-8")
soup2 = BeautifulSoup(html2, "lxml")
print("\nMX classes with product:")
for cls in sorted({c for tag in soup2.find_all(class_=True) for c in tag.get("class") if "product" in c.lower() or "search" in c.lower() or "result" in c.lower()}):
    print(" ", cls, len(soup2.select("." + cls.replace(":", "\\:"))))
print("shoei mentions", html2.lower().count("shoei"))
# any next data
if "__NEXT_DATA__" in html2:
    print("has NEXT_DATA")
if "algolia" in html2.lower():
    print("has algolia")
