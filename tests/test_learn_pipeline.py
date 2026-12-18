import csv
import json

from catalogclean.cli import main
from catalogclean.learn import Model, NaiveBayes, cross_validate, train
from catalogclean.pipeline import evaluate, process

from .conftest import EXAMPLES


def test_naive_bayes_learns_categories():
    nb = NaiveBayes().fit(["steel water bottle", "glass storage jar", "cotton t shirt", "denim jeans"],
                          ["Kitchen", "Kitchen", "Apparel", "Apparel"])
    label, p = nb.predict("insulated steel bottle")
    assert label == "Kitchen" and p > 0.5
    assert abs(sum(nb.predict_proba("jeans").values()) - 1) < 1e-9


def test_train_save_load_roundtrip(tmp_path):
    model = train(EXAMPLES / "reference_catalog.csv", {"Tamarind Home": ["tamarind"]})
    assert model.brands["tamarind"] == "Tamarind Home"
    path = tmp_path / "m.json"
    model.save(path)
    again = Model.load(path)
    assert again.brands == model.brands
    assert again.classifier.predict("Stridewell Running Shoes UK 8")[0] == "Footwear"
    assert cross_validate(EXAMPLES / "reference_catalog.csv") > 0.95


def test_review_queue_rules():
    model = train(EXAMPLES / "reference_catalog.csv")
    schema = json.loads((EXAMPLES / "schema.json").read_text())
    rows = process([{"id": "1", "title": "Kestrel T-Shirt Black Cotton Size M"},
                    {"id": "2", "title": "Kestrel T-Shirt Black Cotton"},
                    {"id": "3", "title": "Mystery Water Bottle Steel 500 ml"}], model, schema)
    by = {r["id"]: r for r in rows}
    assert not by["1"]["review"] and by["1"]["category"] == "Apparel"
    assert by["2"]["review_reasons"] == "missing size"
    assert "low confidence brand" in by["3"]["review_reasons"]


def test_evaluate_counts_wrong_and_missing(tmp_path):
    gold = tmp_path / "gold.csv"
    gold.write_text("id,colour,size\n1,Black,M\n2,Red,L\n")
    rows = [{"id": "1", "colour": "Black", "size": "M", "review": False},
            {"id": "2", "colour": "Blue", "size": "", "review": False}]
    ev = evaluate(rows, gold)
    assert ev["colour"] == {"precision": 0.5, "recall": 0.5, "support": 2}
    assert ev["size"] == {"precision": 1.0, "recall": 0.5, "support": 2}
    assert ev["auto_accepted_error_rate"] == 0.5


def test_cli_end_to_end(tmp_path, capsys):
    model = tmp_path / "model.json"
    assert main(["train", str(EXAMPLES / "reference_catalog.csv"), "--model", str(model)]) == 0
    out = tmp_path / "out"
    code = main(["extract", str(EXAMPLES / "marketplace_titles.csv"), "--model", str(model),
                 "--schema", str(EXAMPLES / "schema.json"), "--gold", str(EXAMPLES / "labels.csv"),
                 "--out", str(out), "--max-review", "0.2"])
    assert code == 1  # about 30% of the noisy example needs review
    clean = list(csv.DictReader((out / "clean_catalog.csv").open()))
    review = list(csv.DictReader((out / "review_queue.csv").open()))
    assert len(clean) + len(review) == 300 and all(r["review"] == "False" for r in clean)
    data = json.loads((out / "attributes.json").read_text())
    assert data["evaluation"]["brand"]["recall"] >= 0.95
    assert "Accuracy against labelled titles" in (out / "summary.md").read_text()


def test_cli_rejects_file_without_title(tmp_path, capsys):
    bad = tmp_path / "x.csv"
    bad.write_text("foo,bar\n1,2\n")
    assert main(["extract", str(bad)]) == 2
    assert "no title column" in capsys.readouterr().err
