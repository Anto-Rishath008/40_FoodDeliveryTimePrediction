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


def test_recorded_serving_gates():
    report = json.loads((ROOT / "review/performance.json").read_text())
    base, final = report["baseline"], report["reused_connections"]
    assert base["version"]["model_version"] == final["version"]["model_version"] == evidence("receipt")["bundle"]
    for workers, old, new in zip((1, 8), base["http"], final["http"], strict=True):
        assert old["clients"] == new["clients"] == workers and old["n"] == new["n"] == 224
        assert new["p95_ms"] < old["p95_ms"] and new["per_second"] >= old["per_second"]
    for record in (base, final):
        assert record["ingest"]["median_ms"] == sorted(record["ingest"]["warm_ms"])[2]
    assert final["ingest"]["median_ms"] < base["ingest"]["median_ms"]
    paths = final["inference"]["paths"]
    assert paths["scalar"]["median_ms"] < paths["batch_code"]["median_ms"]
    race = report["concurrency"]
    assert race["version"] == final["version"]["commit_sha"]
    assert race["writers"] == ["already applied", "applied"] and race["mixed_or_failed"] == 0
    assert race["old_reads"] > 0 and race["new_reads"] > 0 and race["unchanged_quotes"] == 112
    plans = json.loads((ROOT / "review/incremental.json").read_text())
    assert plans["lookup_parity"]["serving"] == {"rows": 136000, "mismatches": 0}
    for key in ("zone", "merchant"):
        for branch in ("base", "feed"):
            name = branch + "_" + key
            assert name in json.dumps(plans["after"][key]["median_plan"])
            assert name not in json.dumps(plans["before"][key]["median_plan"])


if __name__ == "__main__":
    test_documents()
    test_consistency()
    print("Document links, CSV population, daily weighting, judge and model receipts verified")
