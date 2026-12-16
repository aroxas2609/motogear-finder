from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx

html = Path("data/sbs_home_q.html").read_text(encoding="utf-8")

# Common Algolia frontend config patterns
patterns = {
    "appId": re.findall(r'appId["\']?\s*[:=]\s*["\']([A-Z0-9]+)["\']', html),
    "apiKey": re.findall(r'apiKey["\']?\s*[:=]\s*["\']([a-f0-9]+)["\']', html),
    "indexName": re.findall(r'indexName["\']?\s*[:=]\s*["\']([^"\']+)["\']', html),
    "searchOnly": re.findall(r'search[-_]?only[^"\']*["\']([a-f0-9]+)["\']', html, re.I),
    "algoliaHost": re.findall(r'([a-z0-9-]+\.algolia\.net)', html, re.I),
    "customHost": re.findall(r'(algolia\.sportsbikeshop\.co\.uk[^"\']*)', html, re.I),
}
for k, v in patterns.items():
    print(k, list(dict.fromkeys(v))[:10])

# Dump nearby context for algolia config blobs
for m in re.finditer(r'.{0,80}algolia.{0,160}', html, re.I):
    chunk = m.group(0).replace("\n", " ")
    if any(x in chunk.lower() for x in ("appid", "apikey", "index", "application")):
        print("CTX:", chunk[:220])
