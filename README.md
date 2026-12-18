# catalogclean

[![CI](https://github.com/nikbhtt/catalogclean/actions/workflows/ci.yml/badge.svg)](https://github.com/nikbhtt/catalogclean/actions/workflows/ci.yml)

Turn messy marketplace product titles into clean catalog attributes: brand, category, size, pack quantity, colour and material. Each value has a confidence score. Rows the tool is not sure about go to a review queue instead of straight into the catalog. Pure Python, no dependencies.

## The problem

Sellers and suppliers send titles like `Hot Sale quillo Water Bottle 750ML SS x4 Navy` or `brightloom jeans - set of 4 - 30w x 30l - denim - white`. Before a product can be filtered, compared or listed on another channel, someone has to split that into brand, size, colour and material fields. Doing it by hand does not scale, and a fully automatic pass silently writes wrong values into the catalog.

## How it works

1. **Learn from what you already have.** `catalogclean train` reads a clean reference catalog (title, brand, category). It builds a brand lexicon, with optional aliases, and trains a naive Bayes category classifier on the title words. It reports 5-fold cross-validated category accuracy.
2. **Extract with rules that know marketplace spelling.** The extractor understands colour and material synonyms and abbreviations (`blk`, `gry`, `nvy`, `SS`, `100% Cotton`). It reads size formats such as `32W x 34L`, `UK8`, `uk-9.5`, `750ML`, `1.5 Ltr` (stored as 1500 ml), `128gb`, `30 x 20 cm` and `Size: M`, and pack formats such as `Pack of 3`, `3 Pack`, `Set of 6` and `x4`. Each character of the title is used at most once and the longest match wins, so `Navy Blue` is one colour and `Rose Gold` is a colour, not gold.
3. **Score and route.** Every attribute gets a confidence score. A full or known value scores 0.95, an abbreviation 0.8, several conflicting colours 0.55, and a brand guessed from the first word 0.35. A per-category schema says which attributes are required, for example apparel needs a size and a material. A row goes to review when a required attribute is missing or any score is under `--min-confidence` (default 0.7).

## Quick start

```bash
pip install -e ".[dev]"
python examples/make_data.py            # regenerates the synthetic example files
catalogclean train examples/reference_catalog.csv --model model.json
catalogclean extract examples/marketplace_titles.csv --model model.json \
    --schema examples/schema.json --gold examples/labels.csv --out out
```

Outputs in `out/`:
- `clean_catalog.csv`: rows that passed, ready to load;
- `review_queue.csv`: rows that need a person, each with its reasons (for example `missing size` or `low confidence colour (0.55)`) and notes (for example `several colours found: Red, Black`);
- `attributes.json`: every row with a confidence score per attribute, plus the summary and evaluation;
- `summary.md`: fill rates, review reasons and, with `--gold`, precision and recall per attribute.

`--max-review 0.2` exits with code 1 when more than 20% of rows need review, so a supplier feed can be held back automatically.

## Example result

The bundled example has 300 noisy synthetic titles from 10 invented brands, 3 of them unknown to the model, across apparel, footwear, kitchen and electronics. 211 rows are auto-accepted and 89 go to review. On the labelled set, brand, category, pack and material reach 100% precision and recall, size reaches 93.8% recall, and colour 97.5%. None of the auto-accepted rows has a wrong value.

Be careful reading these numbers. The generator uses the same vocabulary as the extractor, so they show how the tool copes with noise (casing, order, separators, abbreviations, marketing words, typos and missing fields), not how it does on a real catalog. The misses are real gaps: sizes written only as a word (`Large`), and colour typos. On real data, label a sample of a few hundred rows and pass it with `--gold` to measure.

## Design choices

- **Review queue instead of silent guesses.** Low-confidence and missing values are routed to a person, so the clean output stays trustworthy.
- **Learned where the data is learnable.** Category and brand vocabularies differ per business, so they come from your own catalog. Universal patterns such as sizes, units and pack counts are rules.
- **One canonical form per value.** Litres become millilitres, `gry` becomes Grey, and `30w/32l` becomes `30W x 32L`, so values group and filter correctly.
- **No dependencies.** It runs anywhere Python 3.10+ runs, including locked-down environments.

## Tests

```bash
pytest -q
```

26 tests cover size, pack and colour formats, overlap rules, brand guessing after marketing words, the classifier, saving and loading the model, review rules, evaluation maths and the CLI. CI runs them on Python 3.10 and 3.12.

Open-source demo project, built from scratch on synthetic data with invented brands. MIT licence.
