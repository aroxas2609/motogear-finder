from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx

html = Path("data/sbs_home_q.html").read_text(encoding="utf-8")
m = re.search(r"window\.sbscfg=(\{.*?\});</script>", html)
if not m:
    # broader
    m = re.search(r"window\.sbscfg=(\{.*\})", html)
print("match", bool(m))
raw = m.group(1)
# sbscfg may contain nested braces; try json after cleanup
# Extract with a small JS-like parse: find balanced braces from first {
start = html.index("window.sbscfg=") + len("window.sbscfg=")
depth = 0
end = None
for i, ch in enumerate(html[start:], start=start):
    if ch == "{":
        depth += 1
    elif ch == "}":
        depth -= 1
        if depth == 0:
            end = i + 1
            break
cfg = json.loads(html[start:end])
print(json.dumps(cfg.get("algolia"), indent=2)[:2000])

alg = cfg["algolia"]
app_id = alg["client"]["app_id"]
api_key = alg["client"]["api_key"]
host = alg["client"]["host"]
index = alg["index"]
# Guess index name from env/territory
print("index cfg", index)

# Typical index naming
candidates = []
env = index.get("env", "prod")
territory = index.get("territory", "UK")
for name in [
    index.get("name"),
    index.get("products"),
    f"products_{env}_{territory}",
    f"{env}_{territory}_products",
    f"prod_UK_products",
    f"products",
]:
    if name:
        candidates.append(name)
# also scan html for index names
candidates += re.findall(r'["\']([A-Za-z0-9_\-]*product[A-Za-z0-9_\-]*)["\']', html)
candidates = list(dict.fromkeys(candidates))
print("candidates", candidates[:20])

# Try Algolia search on custom host or standard
for index_name in candidates[:10]:
    for base in [
        f"https://{host}",
        f"https://{app_id}-dsn.algolia.net",
        f"https://{app_id}-1.algolianet.com",
    ]:
        url = f"{base}/1/indexes/{index_name}/query"
        try:
            r = httpx.post(
                url,
                headers={
                    "X-Algolia-Application-Id": app_id,
                    "X-Algolia-API-Key": api_key,
                    "Content-Type": "application/json",
                },
                json={"query": "shoei nxr2", "hitsPerPage": 5},
                timeout=20,
            )
            print(r.status_code, base, index_name, r.text[:180].replace("\n", " "))
            if r.status_code == 200:
                data = r.json()
                print("hits", len(data.get("hits", [])))
                if data.get("hits"):
                    print(json.dumps(data["hits"][0], indent=2)[:800])
                raise SystemExit(0)
        except SystemExit:
            raise
        except Exception as exc:
            print("err", base, index_name, exc)
