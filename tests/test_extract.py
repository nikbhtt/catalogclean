import pytest

from catalogclean.extract import extract

BRANDS = {"kestrel": "Kestrel", "tamarind home": "Tamarind Home", "voltix": "Voltix", "peakline": "Peakline"}


def attrs(title):
    e = extract(title, BRANDS)
    return {k: a.value for k, a in e.attrs.items()}, e


def test_full_apparel_title():
    got, e = attrs("NEW!! Kestrel T-Shirt Navy Blue 100% Cotton Size XL Pack of 2")
    assert got == {"brand": "Kestrel", "size": "XL", "pack": 2, "colour": "Navy", "material": "Cotton"}
    assert e.product_name == "T-Shirt"
    assert all(a.confidence >= 0.9 for a in e.attrs.values())


@pytest.mark.parametrize("text,size", [
    ("Kestrel Jeans 32W x 34L", "32W x 34L"), ("Kestrel Jeans 30w/32l", "30W x 32L"),
    ("Peakline Sneakers uk-8", "UK 8"), ("Peakline Sandals UK9.5", "UK 9.5"),
    ("Tamarind Home Bottle 750ML", "750 ml"), ("Tamarind Home Jar 1.5 Ltr", "1500 ml"),
    ("Voltix Pen Drive 128gb", "128 GB"), ("Tamarind Home Tray 30 x 20 cm", "30 x 20 cm"),
    ("Kestrel Hoodie Size: m", "M"),
])
def test_size_formats_normalise(text, size):
    assert attrs(text)[0]["size"] == size


def test_single_letters_need_a_size_label():
    # "L" in "L-shaped" must not become a size
    got, _ = attrs("Kestrel L-shaped Desk Organiser")
    assert "size" not in got


@pytest.mark.parametrize("text,pack", [("Kestrel Socks Set of 6", 6), ("Kestrel Socks 3 Pack", 3),
                                       ("Kestrel Socks x4", 4), ("Kestrel Socks", 1)])
def test_pack_quantity(text, pack):
    assert attrs(text)[0]["pack"] == pack


def test_dimensions_are_not_read_as_pack():
    got, _ = attrs("Tamarind Home Tray 30 x 20 cm")
    assert got["pack"] == 1


def test_longest_alias_wins_and_abbreviations_score_lower():
    got, e = attrs("Kestrel Hoodie blk Off White")
    assert got["colour"] == "Black" and e.attrs["colour"].confidence == 0.55  # two colours -> review
    got, e = attrs("Tamarind Home Bottle SS 500 ml")
    assert got["material"] == "Stainless Steel" and e.attrs["material"].confidence == 0.8


def test_rose_gold_is_one_colour_not_gold_material():
    got, _ = attrs("Voltix Phone Case Rose Gold Silicone")
    assert got["colour"] == "Rose Gold" and got["material"] == "Silicone"


def test_unknown_brand_is_a_low_confidence_guess_after_noise():
    got, e = attrs("Hot Sale quillo Water Bottle 500 ml")
    assert got["brand"] == "Quillo" and e.attrs["brand"].source == "guess"
    assert e.attrs["brand"].confidence < 0.5


def test_known_brand_anywhere_in_title():
    got, e = attrs("Water Bottle by Tamarind Home 500 ml")
    assert got["brand"] == "Tamarind Home" and e.attrs["brand"].confidence == 0.8
