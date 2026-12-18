"""Rule-based attribute extraction with spans and confidence scores."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .vocab import (COLOURS, LETTER_SIZES, MATERIALS, NOISE, PACK_PATTERNS, SIZE_PATTERNS, UNIT_CANON,
                    alias_index)

_COLOUR_INDEX = alias_index(COLOURS)
_MATERIAL_INDEX = alias_index(MATERIALS)


@dataclass
class Attr:
    value: str | int | None
    confidence: float
    source: str = ""            # "exact", "alias", "pattern", "lexicon", "guess", "model", "default"
    note: str = ""


@dataclass
class Extraction:
    title: str
    attrs: dict[str, Attr] = field(default_factory=dict)
    product_name: str = ""

    def value(self, key: str):
        a = self.attrs.get(key)
        return a.value if a else None


def _num(text: str) -> str:
    f = float(text)
    return str(int(f)) if f.is_integer() else str(f)


class Spans:
    """Tracks which characters of the title are already explained."""

    def __init__(self, n: int):
        self.used = [False] * n

    def free(self, a: int, b: int) -> bool:
        return not any(self.used[a:b])

    def take(self, a: int, b: int) -> None:
        for i in range(a, b):
            self.used[i] = True


def _find_aliases(low: str, index: list[tuple[str, str]], spans: Spans) -> list[tuple[str, str, int, int]]:
    hits = []
    for alias, canon in index:
        for m in re.finditer(r"(?<![\w])" + re.escape(alias) + r"(?![\w])", low):
            if spans.free(m.start(), m.end()):
                spans.take(m.start(), m.end())
                hits.append((canon, alias, m.start(), m.end()))
    return sorted(hits, key=lambda h: h[2])


def _vocab_attr(hits: list[tuple[str, str, int, int]], kind: str) -> Attr | None:
    if not hits:
        return None
    values = list(dict.fromkeys(h[0] for h in hits))
    canon, alias = hits[0][0], hits[0][1]
    exact = alias == canon.lower() or len(alias) > 3
    if len(values) > 1:
        return Attr(canon, 0.55, "alias", f"several {kind}s found: {', '.join(values)}")
    return Attr(canon, 0.95 if exact else 0.8, "exact" if exact else "alias")


def _size(title: str, spans: Spans) -> Attr | None:
    for kind, pat in SIZE_PATTERNS:
        for m in pat.finditer(title):
            if not spans.free(m.start(), m.end()):
                continue
            g = m.groups()
            if kind == "waist":
                value = f"{g[0]}W x {g[1]}L"
            elif kind == "shoe":
                value = f"{g[0].upper()} {g[1]}"
            elif kind == "dimensions":
                dims = [_num(x) for x in g[:3] if x]
                value = " x ".join(dims) + " " + UNIT_CANON[g[3].lower()]
            elif kind == "volume":
                unit = UNIT_CANON[g[1].lower()]
                ml = float(g[0]) * (1000 if unit == "L" else 1)
                value = f"{_num(str(ml))} ml"   # one unit, so 1 L and 1000 ml compare equal
            elif kind in ("weight", "storage"):
                value = f"{_num(g[0])} {UNIT_CANON[g[1].lower()]}"
            else:
                letter = (g[0] or g[1]).lower()
                value = LETTER_SIZES[letter]
                spans.take(m.start(), m.end())
                return Attr(value, 0.95 if g[0] else 0.8, "pattern", "letter size")
            spans.take(m.start(), m.end())
            return Attr(value, 0.95, "pattern", kind)
    return None


def _pack(title: str, spans: Spans) -> Attr:
    for pat in PACK_PATTERNS:
        for m in pat.finditer(title):
            if spans.free(m.start(), m.end()):
                n = int(m.group(1))
                if 1 <= n <= 500:
                    spans.take(m.start(), m.end())
                    return Attr(n, 0.9, "pattern")
    return Attr(1, 0.6, "default", "no pack size in title; assumed 1")


def _brand(title: str, low: str, brands: dict[str, str], spans: Spans) -> Attr | None:
    for key in sorted(brands, key=len, reverse=True):
        m = re.search(r"(?<![\w])" + re.escape(key) + r"(?![\w])", low)
        if m and spans.free(m.start(), m.end()):
            spans.take(m.start(), m.end())
            at_start = not NOISE.sub(" ", low[: m.start()]).strip(" -|[(,")
            return Attr(brands[key], 0.95 if at_start else 0.8, "lexicon")
    # unknown brand: marketplaces usually put it first
    pos = 0
    while True:  # skip leading marketing words such as "Hot Sale" or "NEW!!"
        m = NOISE.match(title, pos)
        if not m or m.end() == pos:
            break
        pos = m.end()
        while pos < len(title) and title[pos] in " -|,":
            pos += 1
    m = re.compile(r"([A-Za-z][\w&'.-]+)").match(title, pos)
    if m and spans.free(m.start(1), m.end(1)) and not NOISE.fullmatch(m.group(1)):
        spans.take(m.start(1), m.end(1))
        word = m.group(1)
        return Attr(word if not word.islower() else word.capitalize(), 0.35, "guess",
                    "first word, not a known brand")
    return None


def _tidy(word: str) -> str:
    """Title-case a word unless its casing already carries meaning (USB, T-Shirt)."""
    if word.isupper() and len(word) <= 3:
        return word
    if word.islower() or word.isupper():
        return "-".join(p[:1].upper() + p[1:].lower() for p in word.split("-"))
    return word


def extract(title: str, brands: dict[str, str] | None = None) -> Extraction:
    """Extract brand, size, pack, colour and material from one product title.

    *brands* maps lower-case brand names (and aliases) to their canonical form.
    """
    title = re.sub(r"\s+", " ", title or "").strip()
    low = title.lower()
    spans = Spans(len(title))
    out = Extraction(title)
    brand = _brand(title, low, brands or {}, spans)
    if brand:
        out.attrs["brand"] = brand
    size = _size(title, spans)
    if size:
        out.attrs["size"] = size
    out.attrs["pack"] = _pack(title, spans)
    colour = _vocab_attr(_find_aliases(low, _COLOUR_INDEX, spans), "colour")
    if colour:
        out.attrs["colour"] = colour
    material = _vocab_attr(_find_aliases(low, _MATERIAL_INDEX, spans), "material")
    if material:
        out.attrs["material"] = material
    rest = "".join(ch if not spans.used[i] else " " for i, ch in enumerate(title))
    rest = NOISE.sub(" ", rest)
    rest = re.sub(r"[\[\](),/:;+]+|(?<!\w)[-–]+|[-–]+(?!\w)", " ", rest)
    words = [w for w in rest.split() if not re.fullmatch(r"\d+%?|size|with|and|in|of|&", w, re.I)]
    out.product_name = " ".join(_tidy(w) for w in words)
    return out
