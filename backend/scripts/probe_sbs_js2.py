import re

import httpx

url = "https://www.sportsbikeshop.co.uk/scripts/modern/main~core-19748a9cac.js"
text = httpx.get(
    url,
    headers={"User-Agent": "MotoGearFinder/0.1", "Referer": "https://www.sportsbikeshop.co.uk/"},
    timeout=30,
    follow_redirects=True,
).text

# Find function c that builds index name: join(".")
for m in re.finditer(r"function c\([^)]*\)\{[^}]{0,400}\}", text):
    print("FN c:", m.group(0)[:400])
    print("---")

# Broader: sbscfg.algolia.index usage
for m in re.finditer(r".{0,80}sbscfg\.algolia\.index.{0,120}", text):
    print("IDX:", m.group(0).replace("\n", " "))

# Look for .join(".") near index
for m in re.finditer(r".{0,100}join\(\".\"\).{0,100}", text):
    s = m.group(0)
    if "index" in s.lower() or "env" in s or "territory" in s:
        print("JOIN:", s.replace("\n", " "))

# Dump around 'function c('
idx = text.find("function c(")
print("first function c at", idx)
if idx != -1:
    print(text[idx : idx + 500])

# Search for territory/env/locale concatenation
for pat in [
    r"territory.{0,40}locale",
    r"env.{0,20}territory.{0,20}locale",
    r"\[.env.+\.territory",
]:
    hits = re.findall(pat, text)
    print(pat, hits[:10])
