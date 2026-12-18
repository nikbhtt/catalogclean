"""Learn from an existing clean catalog: a brand lexicon and a category classifier."""
from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

TOKEN = re.compile(r"[a-z][a-z]+")
STOP = {"the", "and", "for", "with", "of", "in", "new", "pack", "set", "size", "men", "women", "mens", "womens"}


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall((text or "").lower()) if t not in STOP]


@dataclass
class NaiveBayes:
    """Multinomial naive Bayes over title words, with Laplace smoothing."""
    class_docs: dict[str, int] = field(default_factory=dict)
    word_counts: dict[str, dict[str, int]] = field(default_factory=dict)
    vocab: set[str] = field(default_factory=set)

    def fit(self, texts: list[str], labels: list[str]) -> "NaiveBayes":
        docs, counts = Counter(), defaultdict(Counter)
        for text, label in zip(texts, labels):
            docs[label] += 1
            for t in tokens(text):
                counts[label][t] += 1
                self.vocab.add(t)
        self.class_docs = dict(docs)
        self.word_counts = {k: dict(v) for k, v in counts.items()}
        return self

    def predict_proba(self, text: str) -> dict[str, float]:
        if not self.class_docs:
            return {}
        total_docs = sum(self.class_docs.values())
        words = [t for t in tokens(text) if t in self.vocab]
        v = len(self.vocab) or 1
        scores = {}
        for label, n in self.class_docs.items():
            wc = self.word_counts.get(label, {})
            denom = sum(wc.values()) + v
            s = math.log(n / total_docs)
            for w in words:
                s += math.log((wc.get(w, 0) + 1) / denom)
            scores[label] = s
        top = max(scores.values())
        exp = {k: math.exp(s - top) for k, s in scores.items()}
        z = sum(exp.values())
        return {k: e / z for k, e in sorted(exp.items(), key=lambda kv: -kv[1])}

    def predict(self, text: str) -> tuple[str | None, float]:
        p = self.predict_proba(text)
        if not p:
            return None, 0.0
        label = next(iter(p))
        return label, p[label]


@dataclass
class Model:
    brands: dict[str, str] = field(default_factory=dict)   # lower-case alias -> canonical
    classifier: NaiveBayes = field(default_factory=NaiveBayes)

    def add_brand(self, name: str, *aliases: str) -> None:
        name = name.strip()
        if not name:
            return
        for a in (name, *aliases):
            if a and a.strip():
                self.brands[a.strip().lower()] = name

    def save(self, path: str | Path) -> None:
        nb = self.classifier
        Path(path).write_text(json.dumps({
            "brands": self.brands,
            "classifier": {"class_docs": nb.class_docs, "word_counts": nb.word_counts, "vocab": sorted(nb.vocab)},
        }, indent=1), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "Model":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        c = data.get("classifier", {})
        nb = NaiveBayes(c.get("class_docs", {}), c.get("word_counts", {}), set(c.get("vocab", [])))
        return cls(dict(data.get("brands", {})), nb)


def train(reference_csv: str | Path, brand_aliases: dict[str, list[str]] | None = None) -> Model:
    """Train from a clean catalog with columns title, brand and category."""
    with open(reference_csv, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    if not rows or not {"title", "category"} <= set(rows[0]):
        raise ValueError("reference catalog needs title and category columns (brand is optional)")
    model = Model()
    for r in rows:
        if r.get("brand"):
            model.add_brand(r["brand"])
    for name, aliases in (brand_aliases or {}).items():
        model.add_brand(name, *aliases)
    labelled = [(r["title"], r["category"]) for r in rows if r.get("category")]
    model.classifier.fit([t for t, _ in labelled], [c for _, c in labelled])
    return model


def cross_validate(reference_csv: str | Path, folds: int = 5) -> float:
    """K-fold accuracy of the category classifier on the reference catalog."""
    with open(reference_csv, newline="", encoding="utf-8-sig") as fh:
        rows = [r for r in csv.DictReader(fh) if r.get("category")]
    correct = 0
    for k in range(folds):
        train_rows = [r for i, r in enumerate(rows) if i % folds != k]
        test_rows = [r for i, r in enumerate(rows) if i % folds == k]
        nb = NaiveBayes().fit([r["title"] for r in train_rows], [r["category"] for r in train_rows])
        correct += sum(nb.predict(r["title"])[0] == r["category"] for r in test_rows)
    return correct / len(rows) if rows else 0.0
