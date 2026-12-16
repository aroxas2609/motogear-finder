from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bs4 import BeautifulSoup

from app.retailers.http_utils import fetch_html

html = fetch_html("https://www.sportsbikeshop.co.uk/?q=shoei+helmet", delay=4.0)
print("len", len(html) if html else None)
if not html:
    raise SystemExit(1)

Path("data/sbs_home_q.html").write_text(html, encoding="utf-8")
soup = BeautifulSoup(html, "lxml")
links = [a.get("href") for a in soup.select("a[href*='content_prod']")]
print("prod links", len(links), links[:8])
print("shoei count", html.lower().count("shoei"))
print("nxr", "nxr" in html.lower())

# Look for internal search/API paths in scripts
for pat in [
    r"/api/[^\"']+",
    r"search[^\"']*\.json",
    r"content_prod/\d+",
    r"algolia[^\"']*",
]:
    hits = re.findall(pat, html, re.I)
    if hits:
        print(pat, "=>", list(dict.fromkeys(hits))[:8])
