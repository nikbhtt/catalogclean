"""Command line: catalogclean train / extract."""
from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .learn import Model, cross_validate, train
from .pipeline import evaluate, process, read_titles, summarise, to_markdown, write_outputs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="catalogclean",
                                 description="Pull brand, category, size, pack, colour and material out of product titles.")
    ap.add_argument("--version", action="version", version=f"catalogclean {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train", help="learn brands and categories from a clean reference catalog")
    t.add_argument("reference", help="CSV with title, brand and category columns")
    t.add_argument("--aliases", help="JSON: {\"Brand\": [\"alias\", ...]}")
    t.add_argument("--model", default="model.json")
    e = sub.add_parser("extract", help="extract attributes from a CSV of titles")
    e.add_argument("titles", help="CSV with a title column (and optionally id/sku)")
    e.add_argument("--model", help="model.json from 'train'")
    e.add_argument("--schema", help="JSON of required attributes per category")
    e.add_argument("--min-confidence", type=float, default=0.7)
    e.add_argument("--gold", help="labelled CSV (id + attribute columns) to measure accuracy")
    e.add_argument("--out", help="folder for clean_catalog.csv, review_queue.csv, attributes.json, summary.md")
    e.add_argument("--max-review", type=float, help="exit 1 if more than this share of rows needs review")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "train":
            aliases = json.load(open(args.aliases, encoding="utf-8")) if args.aliases else None
            model = train(args.reference, aliases)
            model.save(args.model)
            acc = cross_validate(args.reference)
            print(f"wrote {args.model}: {len(set(model.brands.values()))} brands, "
                  f"{len(model.classifier.class_docs)} categories, 5-fold category accuracy {acc:.1%}")
            return 0
        model = Model.load(args.model) if args.model else Model()
        schema = json.load(open(args.schema, encoding="utf-8")) if args.schema else None
        rows = process(read_titles(args.titles), model, schema, args.min_confidence)
    except (OSError, ValueError, KeyError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    evaluation = evaluate(rows, args.gold) if args.gold else None
    summary = summarise(rows)
    if args.out:
        for p in write_outputs(rows, args.out, evaluation):
            print(f"wrote {p}")
    else:
        print(to_markdown(summary, evaluation))
    if args.max_review is not None and summary["review"] / max(1, summary["rows"]) > args.max_review:
        print(f"gate failed: {summary['review']} of {summary['rows']} rows need review", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
