"""Run extraction over a catalog file, build the review queue and evaluate."""
from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

from .extract import extract
from .learn import Model

ATTRS = ["brand", "category", "size", "pack", "colour", "material"]
TITLE_COLUMNS = ["title", "product_title", "name", "product_name", "item_name"]
ID_COLUMNS = ["id", "sku", "product_id", "item_id", "asin"]


def read_titles(path: str | Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        cols = {c.strip().lower(): c for c in reader.fieldnames or []}
        tcol = next((cols[c] for c in TITLE_COLUMNS if c in cols), None)
        if tcol is None:
            raise ValueError(f"no title column; expected one of {', '.join(TITLE_COLUMNS)}")
        icol = next((cols[c] for c in ID_COLUMNS if c in cols), None)
        return [{"id": (r.get(icol) or str(i + 1)) if icol else str(i + 1), "title": r.get(tcol) or ""}
                for i, r in enumerate(reader)]


def process(items: list[dict], model: Model | None = None, schema: dict | None = None,
            min_confidence: float = 0.7) -> list[dict]:
    model = model or Model()
    schema = schema or {}
    out = []
    for item in items:
        ex = extract(item["title"], model.brands)
        category, cprob = model.classifier.predict(item["title"])
        row = {"id": item["id"], "title": ex.title, "product_name": ex.product_name}
        conf, notes = {}, []
        if category:
            row["category"] = category
            conf["category"] = round(cprob, 3)
        for key in ("brand", "size", "pack", "colour", "material"):
            a = ex.attrs.get(key)
            row[key] = a.value if a else ""
            if a:
                conf[key] = a.confidence
                if a.note:
                    notes.append(f"{key}: {a.note}")
        required = schema.get("required", {}).get(category or "", schema.get("default", ["brand"]))
        reasons = [f"missing {k}" for k in required if row.get(k) in ("", None)]
        reasons += [f"low confidence {k} ({conf[k]:.2f})" for k in ATTRS
                    if k in conf and conf[k] < min_confidence and k != "pack"]
        row["confidence"] = round(min([conf[k] for k in required if k in conf] or [1.0]), 3)
        row["review"] = bool(reasons)
        row["review_reasons"] = "; ".join(reasons)
        row["notes"] = "; ".join(notes)
        row["_conf"] = conf
        out.append(row)
    return out


def summarise(rows: list[dict]) -> dict:
    n = len(rows) or 1
    coverage = {k: round(sum(1 for r in rows if r.get(k) not in ("", None)) / n, 3) for k in ATTRS}
    reasons = Counter(x.split(" (")[0] for r in rows for x in r["review_reasons"].split("; ") if x)
    return {
        "rows": len(rows),
        "auto_accepted": sum(1 for r in rows if not r["review"]),
        "review": sum(1 for r in rows if r["review"]),
        "coverage": coverage,
        "categories": dict(Counter(r.get("category") or "unknown" for r in rows).most_common()),
        "review_reasons": dict(reasons.most_common()),
    }


def evaluate(rows: list[dict], gold_csv: str | Path) -> dict:
    """Precision and recall per attribute against a labelled file (id + attribute columns)."""
    with open(gold_csv, newline="", encoding="utf-8-sig") as fh:
        gold = {r["id"]: r for r in csv.DictReader(fh)}
    result = {}
    for k in ATTRS:
        tp = fp = fn = 0
        for r in rows:
            g = gold.get(r["id"])
            if g is None or k not in g:
                continue
            want = str(g[k]).strip().lower()
            got = str(r.get(k, "")).strip().lower()
            if got and got == want:
                tp += 1
            elif got:
                fp += 1
                fn += 1 if want else 0
            elif want:
                fn += 1
        if tp + fp + fn:
            result[k] = {"precision": round(tp / (tp + fp), 3) if tp + fp else 0.0,
                         "recall": round(tp / (tp + fn), 3) if tp + fn else 0.0, "support": tp + fn}
    accepted = [r for r in rows if not r["review"] and r["id"] in gold]
    def has_error(r: dict) -> bool:
        g = gold[r["id"]]
        return any(k in g and str(r.get(k, "")) != "" and str(r.get(k, "")).lower() != str(g[k]).lower()
                   for k in ATTRS)
    wrong = sum(1 for r in accepted if has_error(r))
    result["auto_accepted_error_rate"] = round(wrong / max(1, len(accepted)), 3)
    return result


OUT_FIELDS = ["id", "title", "brand", "category", "product_name", "size", "pack", "colour", "material",
              "confidence", "review", "review_reasons", "notes"]


def write_outputs(rows: list[dict], out_dir: str | Path, evaluation: dict | None = None) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, subset in (("clean_catalog.csv", [r for r in rows if not r["review"]]),
                         ("review_queue.csv", [r for r in rows if r["review"]])):
        p = out / name
        with p.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=OUT_FIELDS, extrasaction="ignore")
            w.writeheader()
            w.writerows(subset)
        paths.append(p)
    summary = summarise(rows)
    js = out / "attributes.json"
    js.write_text(json.dumps({"summary": summary, "evaluation": evaluation,
                              "rows": [{**{k: r.get(k) for k in OUT_FIELDS}, "confidence_by_attr": r["_conf"]}
                                       for r in rows]}, indent=1), encoding="utf-8")
    md = out / "summary.md"
    md.write_text(to_markdown(summary, evaluation), encoding="utf-8")
    return paths + [js, md]


def to_markdown(summary: dict, evaluation: dict | None = None) -> str:
    lines = ["# Catalog attribute extraction", "",
             f"{summary['rows']} titles: **{summary['auto_accepted']} auto-accepted**, "
             f"**{summary['review']} sent to review**.", "",
             "| Attribute | Filled |", "|---|---:|"]
    lines += [f"| {k} | {v:.0%} |" for k, v in summary["coverage"].items()]
    if summary["review_reasons"]:
        lines += ["", "## Why rows went to review", "", "| Reason | Rows |", "|---|---:|"]
        lines += [f"| {k} | {v} |" for k, v in summary["review_reasons"].items()]
    if evaluation:
        lines += ["", "## Accuracy against labelled titles", "", "| Attribute | Precision | Recall | Labelled |",
                  "|---|---:|---:|---:|"]
        lines += [f"| {k} | {v['precision']:.1%} | {v['recall']:.1%} | {v['support']} |"
                  for k, v in evaluation.items() if isinstance(v, dict)]
        lines += ["", f"Auto-accepted rows with at least one wrong value: "
                  f"{evaluation['auto_accepted_error_rate']:.1%}."]
    return "\n".join(lines) + "\n"
