import re

import httpx

urls = [
    "https://www.sportsbikeshop.co.uk/scripts/modern/main-09dcff4577.js",
    "https://www.sportsbikeshop.co.uk/scripts/modern/main~shared-04ca118039.js",
    "https://www.sportsbikeshop.co.uk/scripts/modern/main~core-19748a9cac.js",
    "https://www.sportsbikeshop.co.uk/scripts/dist/main-8299e26728.js",
]
headers = {"User-Agent": "MotoGearFinder/0.1", "Referer": "https://www.sportsbikeshop.co.uk/"}
for url in urls:
    r = httpx.get(url, headers=headers, timeout=30, follow_redirects=True)
    print("\n==", url, r.status_code, len(r.text))
    if r.status_code != 200:
        continue
    text = r.text
    # index name patterns
    for pat in [
        r'indexName["\']?\s*[:=]\s*["\']([^"\']+)["\']',
        r'["\']index["\']\s*:\s*["\']([^"\']+)["\']',
        r'initIndex\(["\']([^"\']+)["\']\)',
        r'search\([^\)]*["\']([A-Za-z0-9_\-]*(?:prod|product|UK)[A-Za-z0-9_\-]*)["\']',
        r'["\']([A-Za-z0-9_\-]{0,20}prod[A-Za-z0-9_\-]{0,30}UK[A-Za-z0-9_\-]{0,30})["\']',
        r'["\']([A-Za-z0-9_\-]{0,20}UK[A-Za-z0-9_\-]{0,20}prod[A-Za-z0-9_\-]{0,30})["\']',
    ]:
        hits = list(dict.fromkeys(re.findall(pat, text)))
        if hits:
            print(pat, "=>", hits[:20])
    # print snippets around 'initIndex' or 'indexName'
    for key in ["initIndex", "indexName", "products_prod", "algolia"]:
        idx = text.find(key)
        if idx != -1:
            print("CTX", key, text[max(0, idx - 40) : idx + 120].replace("\n", " "))
