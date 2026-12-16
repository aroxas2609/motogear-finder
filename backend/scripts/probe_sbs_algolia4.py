import re

import httpx

# Download more JS that likely contains search UI
pages = httpx.get(
    "https://www.sportsbikeshop.co.uk/",
    headers={"User-Agent": "MotoGearFinder/0.1"},
    timeout=30,
    follow_redirects=True,
).text
scripts = re.findall(r'src="(/scripts/[^"]+\.js)"', pages)
print("page scripts", scripts)

for path in scripts:
    url = "https://www.sportsbikeshop.co.uk" + path
    text = httpx.get(
        url,
        headers={"User-Agent": "MotoGearFinder/0.1", "Referer": "https://www.sportsbikeshop.co.uk/"},
        timeout=30,
        follow_redirects=True,
    ).text
    # Look for short string literals that might be index keys near search helpers
    # Exported search helpers from core: A4, cb, kZ, $P earlier
    if "algolia" in text.lower() or "indexName" in text or "hitsPerPage" in text:
        print("\nFILE", path, len(text))
        for key in ["hitsPerPage", "indexName", "products", "querySuggestions", "autocomplete"]:
            i = 0
            count = 0
            while count < 5:
                idx = text.find(key, i)
                if idx < 0:
                    break
                print(key, text[max(0, idx - 60) : idx + 100].replace("\n", " "))
                i = idx + len(key)
                count += 1

# Also try common Algolia InstantSearch index keys via API with wildcard-ish guesses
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
guesses = []
for base in [
    "products",
    "Products",
    "product",
    "Product",
    "items",
    "skus",
    "variants",
    "catalogue",
    "catalog",
    "search",
    "default",
    "main",
    "all",
    "primary",
]:
    guesses.append(f"prod.{base}.UK.en_GB")
    guesses.append(f"prod.{base}.UK.en_GB.default")
    guesses.append(f"{base}")

print("\nTrying", len(guesses), "index guesses...")
for index_name in guesses:
    r = httpx.post(
        f"https://{host}/1/indexes/{index_name}/query",
        headers=headers,
        json={"query": "shoei", "hitsPerPage": 1},
        timeout=15,
    )
    if r.status_code != 403 or "Index not allowed" not in r.text:
        print("INTERESTING", index_name, r.status_code, r.text[:160])
    if r.status_code == 200:
        print("SUCCESS", index_name)
        print(r.json().get("hits", [])[:1])
        break
else:
    print("No success among guesses")
