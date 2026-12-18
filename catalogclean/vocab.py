"""Built-in vocabularies: colours, materials, sizes and pack quantities."""
from __future__ import annotations

import re

# canonical value -> spellings and abbreviations seen in marketplace titles
COLOURS = {
    "Black": ["black", "blk", "jet black"],
    "White": ["white", "wht", "off white", "off-white", "ivory"],
    "Grey": ["grey", "gray", "gry", "charcoal", "ash grey"],
    "Navy": ["navy", "navy blue", "nvy"],
    "Blue": ["blue", "blu", "sky blue", "royal blue"],
    "Red": ["red", "maroon", "wine red", "burgundy"],
    "Green": ["green", "grn", "olive", "olive green", "mint"],
    "Yellow": ["yellow", "mustard"],
    "Pink": ["pink", "blush", "rose pink"],
    "Brown": ["brown", "brn", "tan", "chocolate"],
    "Beige": ["beige", "cream", "khaki"],
    "Purple": ["purple", "lavender", "violet"],
    "Orange": ["orange", "rust"],
    "Silver": ["silver"],
    "Rose Gold": ["rose gold"],
    "Multicolour": ["multicolour", "multicolor", "multi colour", "multi-color", "assorted"],
}

MATERIALS = {
    "Cotton": ["cotton", "100% cotton", "pure cotton", "organic cotton"],
    "Polyester": ["polyester", "poly"],
    "Linen": ["linen"],
    "Wool": ["wool", "merino", "merino wool"],
    "Denim": ["denim"],
    "Leather": ["leather", "genuine leather", "pu leather", "faux leather"],
    "Stainless Steel": ["stainless steel", "ss", "steel"],
    "Cast Iron": ["cast iron"],
    "Aluminium": ["aluminium", "aluminum"],
    "Glass": ["glass", "borosilicate glass"],
    "Ceramic": ["ceramic", "stoneware"],
    "Bamboo": ["bamboo"],
    "Silicone": ["silicone"],
    "Plastic": ["plastic", "bpa free plastic", "abs"],
    "Wood": ["wood", "wooden", "sheesham wood", "acacia wood"],
    "Mesh": ["mesh", "knit mesh"],
}

LETTER_SIZES = {
    "xs": "XS", "s": "S", "small": "S", "m": "M", "medium": "M", "l": "L", "large": "L",
    "xl": "XL", "xxl": "XXL", "2xl": "XXL", "xxxl": "3XL", "3xl": "3XL", "free size": "Free Size",
}

# Size patterns, most specific first. Each returns (kind, canonical text).
SIZE_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("waist", re.compile(r"\b(\d{2})\s*W\s*[x/]?\s*(\d{2})\s*L\b", re.I)),
    ("shoe", re.compile(r"\b(UK|US|EU)\s*-?\s*(\d{1,2}(?:\.5)?)\b", re.I)),
    ("dimensions", re.compile(r"\b(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)(?:\s*[x×]\s*(\d+(?:\.\d+)?))?\s*(cm|mm|in|inch|inches)\b", re.I)),
    ("volume", re.compile(r"\b(\d+(?:\.\d+)?)\s*(ml|l|ltr|litre|liter|litres|liters)\b", re.I)),
    ("weight", re.compile(r"\b(\d+(?:\.\d+)?)\s*(g|gm|gms|kg|kgs)\b", re.I)),
    ("storage", re.compile(r"\b(\d+)\s*(gb|tb)\b", re.I)),
    ("letter", re.compile(r"\b(?:size\s*[:\-]?\s*)(xs|s|m|l|xl|xxl|2xl|xxxl|3xl)\b|\b(xs|xl|xxl|2xl|xxxl|3xl|free size)\b", re.I)),
]

PACK_PATTERNS = [
    re.compile(r"\b(?:pack|set|combo)\s+of\s+(\d+)\b", re.I),
    re.compile(r"\b(\d+)\s*-?\s*(?:pack|pcs|pieces|pc|piece)\b", re.I),
    re.compile(r"(?<![\w.])[x×]\s*(\d+)\b(?!\s*(?:cm|mm|in))", re.I),
]

UNIT_CANON = {"ml": "ml", "l": "L", "ltr": "L", "litre": "L", "liter": "L", "litres": "L", "liters": "L",
              "g": "g", "gm": "g", "gms": "g", "kg": "kg", "kgs": "kg", "gb": "GB", "tb": "TB",
              "cm": "cm", "mm": "mm", "in": "in", "inch": "in", "inches": "in"}

# Marketing noise removed before the product type is derived.
NOISE = re.compile(
    r"\b(new|latest|hot|sale|offer|best|premium|quality|free shipping|free delivery|combo|original|"
    r"genuine|branded|trendy|stylish|for men|for women|for kids|men's|women's|mens|womens|unisex)\b|[!*|#]+",
    re.I)


def alias_index(table: dict[str, list[str]]) -> list[tuple[str, str]]:
    """(alias, canonical) pairs, longest alias first so 'navy blue' wins over 'blue'."""
    pairs = [(a.lower(), canon) for canon, aliases in table.items() for a in aliases]
    pairs += [(canon.lower(), canon) for canon in table]
    return sorted(set(pairs), key=lambda p: -len(p[0]))
