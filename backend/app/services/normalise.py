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
        "hi-viz",
        "hiviz",
    ]
    lowered = title.lower()
    for colour in colours:
        if colour in lowered:
            return normalise_colour(colour)
    return None
