import json
import re
from pathlib import Path

import httpx

html = Path("data/sbs_home_q.html").read_text(encoding="utf-8")

start = html.index("window.sbscfg=") + len("window.sbscfg=")
depth = 0
for i, ch in enumerate(html[start:], start=start):
    if ch == "{":
        depth += 1
    elif ch == "}":
        depth -= 1
        if depth == 0:
            end = i + 1
            break
cfg = json.loads(html[start:end])
print("full cfg keys", cfg.keys())
print(json.dumps(cfg, indent=2)[:4000])

# Search JS bundles referenced on page for index names
scripts = re.findall(r'src="([^"]+\.js[^"]*)"', html)
print("scripts", len(scripts))
interesting = [s for s in scripts if any(x in s.lower() for x in ("search", "algolia", "main", "app", "chunk"))]
print("interesting scripts", interesting[:20])

alg = cfg["algolia"]
app_id = alg["client"]["app_id"]
api_key = alg["client"]["api_key"]
host = alg["client"]["host"]
headers = {
    "X-Algolia-Application-Id": app_id,
    "X-Algolia-API-Key": api_key,
    "Content-Type": "application/json",
    "Referer": "https://www.sportsbikeshop.co.uk/",
    "Origin": "https://www.sportsbikeshop.co.uk",
}

# list indexes if allowed
for path in ["1/indexes", "1/indexes/*/settings"]:
    url = f"https://{host}/{path}"
    r = httpx.get(url, headers=headers, timeout=20)
    print("GET", path, r.status_code, r.text[:200])

# Try constructed names from locale
locale = alg["index"].get("locale", "en_GB")
env = alg["index"].get("env", "prod")
territory = alg["index"].get("territory", "UK")
guesses = [
    f"{env}_{territory}_{locale}_products",
    f"{env}_{territory}_products",
    f"products_{env}_{territory}_{locale}",
    f"products_{territory}",
    f"SBS_{env}_{territory}",
    f"sbs_{env}_{territory}",
    f"{territory}_products",
    f"product_{env}_{territory}",
]
for index_name in guesses:
    url = f"https://{host}/1/indexes/{index_name}/query"
    r = httpx.post(
        url,
        headers=headers,
        json={"query": "shoei", "hitsPerPage": 2},
        timeout=20,
    )
    print(index_name, r.status_code, r.text[:120].replace("\n", " "))
