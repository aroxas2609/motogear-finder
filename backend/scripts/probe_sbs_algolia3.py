import json
import re

import httpx

core = httpx.get(
    "https://www.sportsbikeshop.co.uk/scripts/modern/main~core-19748a9cac.js",
    headers={"User-Agent": "MotoGearFinder/0.1", "Referer": "https://www.sportsbikeshop.co.uk/"},
    timeout=30,
    follow_redirects=True,
).text

# Calls like c("something") near search, or s("products"
for pat in [
    r'\bc\(["\']([a-zA-Z0-9_.]+)["\']\)',
    r'search\(\s*["\']([a-zA-Z0-9_.]+)["\']',
    r'indexName:c\(["\']([a-zA-Z0-9_.]+)["\']\)',
]:
    print(pat, list(dict.fromkeys(re.findall(pat, core)))[:40])

# Also check shared/main bundles
for url in [
    "https://www.sportsbikeshop.co.uk/scripts/modern/main~shared-04ca118039.js",
    "https://www.sportsbikeshop.co.uk/scripts/modern/main~layout-d4b3370652.js",
    "https://www.sportsbikeshop.co.uk/scripts/modern/main-09dcff4577.js",
]:
    text = httpx.get(
        url,
        headers={"User-Agent": "MotoGearFinder/0.1", "Referer": "https://www.sportsbikeshop.co.uk/"},
        timeout=30,
        follow_redirects=True,
    ).text
    hits = list(dict.fromkeys(re.findall(r'\bc\(["\']([a-zA-Z0-9_.]+)["\']\)', text)))
    search_hits = [h for h in hits if any(x in h.lower() for x in ("prod", "item", "catalog", "search", "sku"))]
    print(url.split("/")[-1], "c() hits", search_hits or hits[:20])

# Try resolved index names
app_id = "DY23O97A2W"
api_key = "0dccc86df55ad63787a617e011ade24b"
host = "algolia.sportsbikeshop.co.uk"
headers = {
    "X-Algolia-Application-Id": app_id,
    "X-Algolia-API-Key": api_key,
    "Content-Type": "application/json",
    "Referer": "https://www.sportsbikeshop.co.uk/",
    "Origin": "https://www.sportsbikeshop.co.uk",
}
for base in ["products", "product", "items", "catalog", "sku", "query"]:
    index_name = f"prod.{base}.UK.en_GB"
    r = httpx.post(
        f"https://{host}/1/indexes/{index_name}/query",
        headers=headers,
        json={"query": "shoei nxr2", "hitsPerPage": 3},
        timeout=20,
    )
    print(index_name, r.status_code, r.text[:140].replace("\n", " "))
    if r.status_code == 200:
        data = r.json()
        print("SUCCESS hits", len(data.get("hits", [])))
        if data.get("hits"):
            print(json.dumps(data["hits"][0], indent=2)[:1000])
        break
