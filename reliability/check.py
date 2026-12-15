"""Fast Git and arithmetic checks. Run from a full clone, no packages or model fitting."""

import hashlib
import json
import math
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = "efd643d61556c230efb3582f825576060fddab86"
PLAN = "dd992113c7568d5cf30b0dcd56c44c5798e75125"
CODE = "caaf9047c855dbccaefbb83c8fc7e0cb4ac3c1f1"
SEAL = "e90b643cda8b5113b2395d8aa896dfd05aa8572b"
LOCK = "8f3c99d05bd1519d71b951f5aff4628306962633"
REPORT = "a600bed5054ac6a518bf4f0cc25876d2ab3fee25"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, encoding="utf-8").strip()


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def provenance():
    assert git("rev-parse", PLAN + "^") == BASE and git("rev-parse", CODE + "^^") == PLAN
    assert git("show", PLAN + ":research/reliability/PROTOCOL.md") == git(
        "show", CODE + ":reliability/PROTOCOL.md"
    )
    for early, late, name in ((CODE, SEAL, "inputs"), (SEAL, LOCK, "forecasts"), (LOCK, REPORT, "results")):
        assert git("rev-parse", late + "^") == early
        assert git("diff", "--name-only", early, late) == "reliability/" + name + ".json"
    git("merge-base", "--is-ancestor", REPORT, "HEAD")
    git(
        "diff",
        "--quiet",
        BASE,
        "--",
        "synth",
        "estimator",
        "research",
        "protocol.json",
        "predictions.csv",
        "evidence",
    )
    git(
        "diff",
        "--quiet",
        REPORT,
        "--",
        *git("ls-tree", "-r", "--name-only", REPORT, "reliability").splitlines(),
    )
    former = load("research/predictions.lock.json")["worlds"]
    seeds = [
        int(hashlib.sha256(f"eta-reliability-v1/{BASE}/{i}".encode()).hexdigest()[:8], 16) for i in (1, 2, 3)
    ]
    assert len({*seeds, load("protocol.json")["seed"], *(r["seed"] for r in former.values())}) == 7
    inputs = load("reliability/inputs.json")
    assert [row["seed"] for row in inputs] == seeds
    assert all(sum(row["counts"].values()) == 500000 for row in inputs)
    assert len(set(load("reliability/forecasts.json"))) == 3


def check():
    result = load("reliability/results.json")
    groups = result["groups"]
    pooled, trials = groups["overall"], result["trials"]
    assert pooled["n"] == 408000 and [t["n"] for t in trials] == [136000] * 3
    for rows in (trials, [groups["ordinary"], groups["festival"]], [groups["alert"], groups["no_alert"]]):
        assert sum(t["n"] for t in rows) == pooled["n"]
        for k, mae in pooled["mae"].items():
            assert math.isclose(sum(t["n"] * t["mae"][k] for t in rows) / pooled["n"], mae)
    for g in groups.values():
        for method in ("raw", "fixed", "cqr"):
            bounds = g[method]
            assert math.isclose(bounds["coverage"] + bounds["low"] + bounds["high"], 1)
        bins = g["iso"]["bins"]
        assert len(bins) == 10 and sum(b["n"] for b in bins) == g["n"]
        ece = sum(b["n"] * abs(b["predicted"] - b["observed"]) for b in bins if b["n"]) / g["n"]
        assert math.isclose(ece, g["iso"]["ece"])

    def saving(row):
        return row["mae"]["spline"] - row["mae"]["hybrid"]

    blocks = result["weekly_gain_and_n"]
    assert len(blocks) == 12 and sum(b[1] for b in blocks) == pooled["n"]
    assert math.isclose(saving(pooled), sum(b[0] for b in blocks) / pooled["n"])
    point = (
        saving(pooled) >= 0.02
        and all(saving(t) > 0 for t in trials)
        and result["paired_ci95"][0] > 0
        and min(saving(groups[k]) for k in ("ordinary", "festival")) >= -0.05
    )
    bad_bounds = [
        k
        for k, g in groups.items()
        if not 0.78 <= g["cqr"]["coverage"] <= 0.82 or g["cqr"]["score"] >= g["fixed"]["score"]
    ]
    bad_risk = [
        k for k, g in groups.items() if g["iso"]["ece"] > 0.02 or g["iso"]["brier"] >= g["prior"]["brier"]
    ]
    assert not point and bad_bounds == ["alert"] and set(bad_risk) == {"unassigned", "alert"}
    print("408000 independent synthetic quotes. Point gain in seconds", round(60 * saving(pooled), 3))
    print("Failed gates for intervals", bad_bounds, "and risk", bad_risk)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    provenance()
    check()
