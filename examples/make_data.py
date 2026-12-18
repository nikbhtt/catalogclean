"""Generate a synthetic reference catalog, messy marketplace titles and their labels.

All brands are invented. Run: python examples/make_data.py
"""
import csv
import random
from pathlib import Path

HERE = Path(__file__).parent
KNOWN = {
    "Apparel": ["Kestrel", "Brightloom", "Aurelia"],
    "Footwear": ["Stridewell", "Peakline"],
    "Kitchen": ["Tamarind Home", "Copperleaf", "Hearthware"],
    "Electronics": ["Voltix", "Zentro"],
}
UNKNOWN = ["Mavora", "Quillo", "Dravik"]
COLOURS = {"Black": ["Black", "BLK", "black"], "White": ["White", "wht", "Off White"], "Grey": ["Grey", "Gray", "gry"],
           "Navy": ["Navy", "Navy Blue", "nvy"], "Blue": ["Blue", "Sky Blue"], "Red": ["Red", "Maroon"],
           "Green": ["Green", "Olive"], "Pink": ["Pink"], "Beige": ["Beige", "Khaki"]}
NOISE = ["NEW!!", "Best Quality", "Free Shipping", "Hot Sale", "Premium", "Trendy", "Stylish", "Original"]


def product(rng, category):
    """Return (parts, gold) for one product. Parts are title chunks; the first is the type."""
    colour = rng.choice(list(COLOURS))
    if category == "Apparel":
        kind = rng.choice(["T-Shirt", "Polo Shirt", "Hoodie", "Jeans", "Kurta"])
        if kind == "Jeans":
            w, l = rng.choice([28, 30, 32, 34, 36]), rng.choice([30, 32, 34])
            size_txt, size = rng.choice([(f"{w}W x {l}L", f"{w}W x {l}L"), (f"{w}W/{l}L", f"{w}W x {l}L")])
            material = "Denim"
            mat_txt = "Denim"
        else:
            letter = rng.choice(["S", "M", "L", "XL", "XXL"])
            words = {"S": "Small", "M": "Medium", "L": "Large", "XL": "X-Large", "XXL": "XX-Large"}
            size_txt, size = rng.choice([(f"Size {letter}", letter), (f"Size: {letter}", letter),
                                         (f"Size {letter}", letter), (words[letter], letter)])
            material = rng.choice(["Cotton", "Polyester", "Linen"])
            mat_txt = {"Cotton": rng.choice(["Cotton", "100% Cotton", "Pure Cotton"])}.get(material, material)
        parts = [kind, mat_txt, None, size_txt]
    elif category == "Footwear":
        kind = rng.choice(["Running Shoes", "Sneakers", "Walking Shoes", "Sandals"])
        n = rng.choice([6, 7, 8, 9, 10, 11])
        size_txt, size = rng.choice([(f"UK {n}", f"UK {n}"), (f"UK{n}", f"UK {n}"), (f"uk-{n}", f"UK {n}")])
        material = "Mesh" if kind != "Sandals" else "Leather"
        parts = [kind, material, None, size_txt]
        mat_txt = material
    elif category == "Kitchen":
        kind = rng.choice(["Water Bottle", "Storage Container", "Lunch Box", "Coffee Mug"])
        ml = rng.choice([350, 500, 750, 1000])
        size_txt, size = rng.choice([(f"{ml} ml", f"{ml} ml"), (f"{ml}ML", f"{ml} ml")])
        if ml == 1000 and rng.random() < 0.5:
            size_txt = rng.choice(["1 Ltr", "1L", "1 litre"])
        material = {"Water Bottle": "Stainless Steel", "Storage Container": "Glass",
                    "Lunch Box": "Stainless Steel", "Coffee Mug": "Ceramic"}[kind]
        mat_txt = rng.choice(["Stainless Steel", "SS"]) if material == "Stainless Steel" else material
        parts = [kind, mat_txt, None, size_txt]
    else:
        kind = rng.choice(["Pen Drive", "Memory Card", "Phone Case", "USB Charger"])
        if kind in ("Pen Drive", "Memory Card"):
            gb = rng.choice([32, 64, 128, 256])
            size_txt, size = rng.choice([(f"{gb} GB", f"{gb} GB"), (f"{gb}GB", f"{gb} GB")])
            material, mat_txt = "", ""
        else:
            size_txt, size = "", ""
            material = "Silicone" if kind == "Phone Case" else "Plastic"
            mat_txt = material
        parts = [kind, mat_txt, None, size_txt]
    return parts, {"category": category, "size": size, "material": material, "colour": colour}


def messy_title(rng, brand, parts, gold):
    kind, mat_txt, _, size_txt = parts
    colour_txt = rng.choice(COLOURS[gold["colour"]])
    if rng.random() < 0.08:            # two colours: should go to review
        other = rng.choice([c for c in COLOURS if c != gold["colour"]])
        colour_txt = f"{colour_txt}/{other}"
    if rng.random() < 0.04:            # typo the rules cannot read
        colour_txt = colour_txt[:-2] + colour_txt[-1] + colour_txt[-2] if len(colour_txt) > 3 else colour_txt
    if rng.random() < 0.08:            # colour left out
        colour_txt, gold["colour"] = "", ""
    pack = 1
    pack_txt = ""
    if rng.random() < 0.3:
        pack = rng.choice([2, 3, 4, 6])
        pack_txt = rng.choice([f"Pack of {pack}", f"{pack} Pack", f"Set of {pack}", f"x{pack}"])
    chunks = [c for c in (mat_txt, colour_txt, size_txt, pack_txt) if c]
    rng.shuffle(chunks)
    sep = rng.choice([" ", " | ", " - ", ", "])
    title = f"{brand} {kind}" + (sep if chunks else "") + sep.join(chunks)
    if rng.random() < 0.4:
        title = f"{rng.choice(NOISE)} {title}" if rng.random() < 0.5 else f"{title} {rng.choice(NOISE)}"
    r = rng.random()
    title = title.upper() if r < 0.1 else title.lower() if r < 0.2 else title
    gold["pack"] = pack
    return title


def main(seed: int = 11) -> None:
    rng = random.Random(seed)
    cats = list(KNOWN)
    with open(HERE / "reference_catalog.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["title", "brand", "category"])
        for _ in range(400):
            cat = rng.choice(cats)
            brand = rng.choice(KNOWN[cat])
            parts, gold = product(rng, cat)
            colour = gold["colour"]
            title = " ".join(x for x in [brand, parts[0], parts[1], colour, parts[3]] if x)
            w.writerow([title, brand, cat])
    titles, labels = [], []
    for i in range(300):
        cat = rng.choice(cats)
        known = rng.random() > 0.08
        brand = rng.choice(KNOWN[cat]) if known else rng.choice(UNKNOWN)
        parts, gold = product(rng, cat)
        title = messy_title(rng, brand, parts, gold)
        sku = f"SKU-{1000 + i}"
        titles.append([sku, title])
        labels.append({"id": sku, "brand": brand, **gold})
    with open(HERE / "marketplace_titles.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["sku", "title"])
        w.writerows(titles)
    with open(HERE / "labels.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["id", "brand", "category", "size", "pack", "colour", "material"])
        w.writeheader()
        w.writerows(labels)


if __name__ == "__main__":
    main()
