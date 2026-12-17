"""Product name and attribute normalisation helpers."""

from __future__ import annotations

import re
import unicodedata

SIZE_PATTERNS = [
    (re.compile(r"\b(xxx?l|xxl|xl|l|m|s|xs)\b", re.I), lambda m: m.group(1).upper()),
    (re.compile(r"\b(eu\s*)?(\d{2})\b", re.I), lambda m: f"EU {m.group(2)}"),
    (re.compile(r"\b(us\s*)?(\d{1,2}(?:\.\d)?)\b", re.I), lambda m: m.group(0).upper()),
]

COLOUR_MAP = {
    "matte black": "matte black",
    "matt black": "matte black",
    "matt": "matte",
    "blk": "black",
    "wh": "white",
    "gry": "grey",
    "gray": "grey",
}

CONDITION_MAP = {
    "brand new": "new",
    "new with tags": "new",
    "bnwt": "new",
    "used": "used",
    "pre-owned": "used",
    "preowned": "used",
    "refurbished": "refurbished",
    "refurb": "refurbished",
    "open box": "open-box",
    "open-box": "open-box",
}

CATEGORY_KEYWORDS = {
    "helmet": "Helmets",
    "boot": "Boots",
    "glove": "Gloves",
    "jacket": "Jackets",
    "pant": "Pants",
    "suit": "Suits",
    "protector": "Protection",
    "armour": "Protection",
    "armor": "Protection",
    "luggage": "Luggage",
    "bag": "Luggage",
}


def strip_accents(value: str) -> str:
    normalised = unicodedata.normalize("NFKD", value)
    return "".join(c for c in normalised if not unicodedata.combining(c))


def normalise_whitespace(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def normalise_name(value: str) -> str:
    text = strip_accents(value or "").lower()
    text = text.replace("nxr-2", "nxr2").replace("smx-6", "smx6").replace("k6 s", "k6s")
    text = re.sub(r"[^\w\s\-+/]", " ", text)
    text = re.sub(r"\b(helmet|boots?|gloves?|jacket|motorcycle|motorbike|full face)\b", " ", text)
    return normalise_whitespace(text)


def normalise_brand(value: str | None) -> str | None:
    if not value:
        return None
    return normalise_whitespace(value).title()


def normalise_colour(value: str | None) -> str | None:
    if not value:
        return None
    colour = normalise_whitespace(value).lower()
    return COLOUR_MAP.get(colour, colour)


def normalise_size(value: str | None) -> str | None:
    if not value:
        return None
    size = normalise_whitespace(value)
    upper = size.upper()
    if re.fullmatch(r"X{0,3}[SML]", upper):
        return upper
    match = re.search(r"(?:EU\s*)?(\d{2})", size, re.I)
    if match:
        return f"EU {match.group(1)}"
    return size


def normalise_condition(value: str | None) -> str:
    if not value:
        return "new"
    key = normalise_whitespace(value).lower()
    return CONDITION_MAP.get(key, key if key in {"new", "used", "refurbished", "open-box", "unknown"} else "unknown")


def infer_category(text: str) -> str | None:
    lowered = text.lower()
    for keyword, category in CATEGORY_KEYWORDS.items():
        if keyword in lowered:
            return category
    return None


def extract_size_from_title(title: str) -> str | None:
    patterns = [
        r"\bsize\s*(eu\s*)?(\d{2}|xxxl|xxl|xl|l|m|s|xs)\b",
        r"\b(eu\s*\d{2})\b",
        r"\b(xxxl|xxl|xl|l|m|s|xs)\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, title, re.I)
        if match:
            return normalise_size(match.group(0).replace("size", "").strip())
    return None


def extract_colour_from_title(title: str) -> str | None:
    colours = [
        "matte black",
        "matt black",
        "gloss black",
        "bright red",
        "black",
        "white",
        "red",
        "blue",
        "yellow",
        "green",
        "orange",
        "grey",
        "gray",
        "silver",
        "fluo",
        "flou",
        "hi-viz",
        "hiviz",
    ]
    lowered = title.lower()
    for colour in colours:
        if colour in lowered:
            return normalise_colour(colour)
    return None


def extract_colour_from_url(url: str, title: str | None = None) -> str | None:
    """Pull colourway from a Shopify-style /products/... slug when the title omits it."""
    if not url:
        return None
    path = url.split("?")[0].rstrip("/")
    slug = path.split("/")[-1].lower().replace("_", "-")
    if not slug or slug in {"products", "product"}:
        return None
    parts = [p for p in slug.split("-") if p]
    if not parts:
        return None

    # Drop leading brand/name tokens that also appear in the title.
    start = 0
    if title:
        title_tokens = re.findall(r"[a-z0-9]+", title.lower())
        for token in title_tokens:
            if start < len(parts) and parts[start] == token:
                start += 1
            elif start < len(parts) and parts[start] in {"and", "the"}:
                start += 1
        # Common Shopify prefix: brand slug before the title tokens.
        if start == 0 and len(parts) > 1:
            # Skip first token if it looks like a brand not in the short title.
            if parts[0] not in title_tokens and parts[0] in {
                "alpinestars",
                "arai",
                "shoei",
                "dainese",
                "ixon",
                "revit",
                "gaerne",
                "sidi",
                "tcx",
                "forma",
                "falco",
            }:
                start = 1
                for token in title_tokens:
                    if start < len(parts) and parts[start] == token:
                        start += 1

    remainder = parts[start:]
    if not remainder:
        # Fallback: keep trailing colour-ish tokens from the full slug.
        colour_words = {
            "black",
            "white",
            "red",
            "blue",
            "yellow",
            "green",
            "orange",
            "grey",
            "gray",
            "silver",
            "fluo",
            "flou",
            "bright",
            "matte",
            "matt",
            "gloss",
            "anthracite",
            "carbon",
        }
        trailing: list[str] = []
        for part in reversed(parts):
            if part in colour_words or part.endswith("fluo") or part.endswith("flou"):
                trailing.append(part)
            elif trailing:
                break
        remainder = list(reversed(trailing))

    if not remainder:
        return None

    label = " ".join(remainder).replace(" flou", " fluo")
    label = re.sub(r"\s+", " ", label).strip()
    if not label:
        return None
    # Prefer multi-word colourways as-is (e.g. "bright red red fluo").
    return label.title()
