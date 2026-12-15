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
    required = ("README.md", "AI_USAGE.md", "DATA.md", "docs/coverage.md", "docs/architecture.md",
                "docs/database.md", "docs/api.md", "docs/evaluation.md", "docs/operations.md",
                "docs/runbook.md", "docs/limitations.md", "docs/serving.md", "docs/research/README.md",
                "reliability/README.md")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for name in required:
        assert (ROOT / name).is_file(), name
        if name != "README.md":
            assert f"]({name})" in readme, name
    documents = list(ROOT.glob("*.md"))
    for folder in ("docs", "research", "review", "reliability"):
        documents.extend((ROOT / folder).rglob("*.md"))
    for path in documents:
        for target in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
            if "://" not in target:
                local = (path.parent / target).resolve()
                assert local.is_relative_to(ROOT) and local.is_file(), (path, target)


def test_consistency():
    seal = json.loads((ROOT / "seal.json").read_text())
    scores = evidence("score")
    judge = evidence("judge")
    with (ROOT / "predictions.csv").open(newline="") as file:
        rows = csv.reader(file)
        columns = json.loads((ROOT / "protocol.json").read_text())["submission_columns"]
        assert next(rows) == columns == ["order_id", "predicted_delivery_minutes"]
        ids = set()
        for key, value in rows:
            assert key not in ids and key.isdigit()
            assert re.fullmatch(r"[0-9]+\.[0-9]{6}", value)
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


def test_history_measurements_and_adaptation():
    plans, pressure, partitions = evidence("plans"), evidence("pressure"), evidence("partitions")
    assert plans["rows"] == pressure["rows"] == 500000
    assert plans["identical_results"] and pressure["identical_results"]
    for kind in ("zone", "merchant"):
        index = kind + "_accepted_idx"
        assert index not in json.dumps(plans["before"][kind]["median_plan"])
        assert index in json.dumps(plans["after"][kind]["median_plan"])
    assert "zone_accepted_idx" not in json.dumps(pressure["before"]["median_plan"])
    assert "zone_accepted_idx" in json.dumps(pressure["after"]["median_plan"])
    assert partitions["identical_zone_counts"]
    assert partitions["flat"]["n"] == partitions["monthly"]["n"] == 636000
    assert partitions["flat"]["relations"] == ["flat"]
    assert partitions["monthly"]["relations"] == ["hist_may"]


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
