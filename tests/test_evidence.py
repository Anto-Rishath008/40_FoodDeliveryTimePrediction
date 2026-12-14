"""Check the tracked repository on the host and in the isolated test container."""
import csv
import json
import math
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def evidence(name):
    return json.loads((ROOT / "evidence" / (name + ".json")).read_text())


def test_documents():
    assert (ROOT / "README.md").is_file() and (ROOT / "docs/coverage.md").is_file()
    for path in [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md")]:
        for target in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if "://" not in target:
                assert (path.parent / target).is_file(), (path, target)


def test_consistency():
    seal = json.loads((ROOT / "seal.json").read_text())
    scores = evidence("score")
    judge = evidence("judge")
    with (ROOT / "predictions.csv").open(newline="") as file:
        rows = csv.reader(file)
        assert next(rows) == ["order_id", "predicted_delivery_minutes"]
        ids = set()
        for key, value in rows:
            assert key not in ids and key.isdigit()
            assert math.isfinite(float(value)) and float(value) > 0
            ids.add(key)
    assert len(ids) == seal["files"]["quotes"]["count"] == scores["overall"]["n"]
    for group, values in judge.items():
        for name, expected in values.items():
            assert math.isclose(scores[group][name], expected)
    for key in ("mae", "ridge", "median", "mean", "signed", "under_by_over_10"):
        weighted = sum(day[key] * day["n"] for day in scores["daily"].values()) / len(ids)
        assert math.isclose(weighted, scores["overall"][key])
    assert evidence("refit")["sha256"] == evidence("receipt")["bundle"]


def test_published_risk_counts():
    scores = evidence("score")
    assert [round(scores[g]["n"] * scores[g]["under_by_over_10"])
            for g in ("ordinary", "festival", "overall")] == [12295, 11837, 24132]
    worst = max(scores["daily"], key=lambda d: scores["daily"][d]["mae"])
    assert worst == "2025-05-18"
    assert round(100 * scores["daily"][worst]["under_by_over_10"], 2) == 36.45
    plans = json.loads((ROOT / "review/serving.json").read_text())
    assert plans["rows"] == 636000
    assert plans["lookup_parity"]["serving"] == {"rows": 136000, "mismatches": 0}
    assert plans["lookup_parity"]["public"]["mismatches"] == 135973


if __name__ == "__main__":
    test_documents()
    test_consistency()
    print("Document links, CSV population, daily weighting, judge and model receipts verified")
