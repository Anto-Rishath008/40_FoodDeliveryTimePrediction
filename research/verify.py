"""Check the supplement against Git and recompute aggregate comparisons, without fitting."""
import ast
import hashlib
import json
import math
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "research"
BASE = "6c6f8fa1f921a1a945eeaf0744518a0820daa17d"
PLAN = "4654df644bda61620095b2ef510f8c6bdde43cab"
RESULT = "9564e5a1ed2cd61750fe60694ff8c18c4900da4e"
REPORT = "410d5e73bc470fb681f17722eca9e24eac2d6f91"
AUDIT = "652b82c276d4e516fe4b02ce57e506a5bb8f7062"


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, encoding="utf-8").strip()


def load(path):
    return json.loads((LAB / path).read_text(encoding="utf-8"))


def same(a, b):
    assert math.isclose(a, b, abs_tol=1e-9, rel_tol=0), (a, b)


def provenance(lock, score):
    git("merge-base", "--is-ancestor", AUDIT, "HEAD")
    chain = [BASE, PLAN, lock["frozen"], score["lock_commit"], RESULT, REPORT]
    for parent, child in zip(chain, chain[1:]):
        assert git("rev-parse", child + "^") == parent
    assert git("rev-parse", AUDIT + "^^") == REPORT
    assert git("diff", "--name-only", BASE, PLAN) == "research/PROTOCOL.md"
    assert git("diff", "--name-only", chain[2], chain[3]) == "research/predictions.lock.json"
    assert git("diff", "--name-only", chain[3], RESULT) == "research/secondary_results.json"
    git("diff", "--exit-code", "--quiet", BASE, "--", "synth", "protocol.json", "estimator",
        "evaluation", "seal.json", "predictions.csv", "evidence")
    git("diff", "--exit-code", "--quiet", PLAN, "--", "research/PROTOCOL.md")
    for path in git("ls-files", "research").splitlines():
        if path == "research/verify.py":
            continue
        ref = AUDIT if path.startswith("research/supplement/") else RESULT
        if path.endswith(".py"):
            # Only import-order lint comments differ from the reviewed replay sources.
            archived = git("show", f"{ref}:{path}")
            current = (ROOT / path).read_text(encoding="utf-8")
            assert ast.dump(ast.parse(archived)) == ast.dump(ast.parse(current)), path
        else:
            git("diff", "--exit-code", "--quiet", ref, "--", path)


def selected():
    dev = load("development.json")
    weights = [v["validation"] for v in load("parity.json")["folds"].values()]
    runs = dev["complete"]
    base = runs["release"]
    eligible = []
    for name, run in runs.items():
        assert run["n"] == sum(weights) == 251496
        same(sum(a * n for a, n in zip(run["fold"], weights, strict=True)) / run["n"], run["mae"])
        gains = [a - b for a, b in zip(base["fold"], run["fold"])]
        if (base["mae"] - run["mae"] >= .02 and min(gains) >= -.02 and sum(g > 0 for g in gains) >= 3
                and all(v["mae"] - base["slices"][c]["mae"] <= .1 for c, v in run["slices"].items())):
            eligible.append(name)
    limit = min(runs[k]["mae"] for k in eligible) + .002
    best = min((k for k in eligible if runs[k]["mae"] <= limit), key=lambda k: runs[k]["predict_s"])
    assert best == dev["choice"]["selected"]
    return best


def check():
    if not __debug__:
        raise RuntimeError("Run Python with assertions enabled")
    lock, score = load("predictions.lock.json"), load("secondary_results.json")
    provenance(lock, score)
    winner = selected()
    assert lock["parent"] == BASE and score["candidate"] == winner
    audit = load("supplement/verification.json")
    worlds = score["worlds"]
    assert len(worlds) == len(lock["worlds"]) == 3
    seeds = {load("../protocol.json")["seed"]}
    for i, world in enumerate(worlds, 1):
        seed = int(hashlib.sha256(f"eta-secondary-v1/{BASE}/{i}".encode()).hexdigest()[:8], 16)
        receipt = lock["worlds"][str(i)]
        assert seed == receipt["seed"] and seed not in seeds
        seeds.add(seed)
        assert receipt["audit"]["fit"] + receipt["audit"]["embargo"] == 500000
        assert world["all"]["saving"] > 0 and world["all"]["n"] == 136000
        weeks = score["week_sums_counts"][i-1]
        assert len(weeks) == 4 and sum(n for _, n in weeks) == 136000
        same(sum(s for s, _ in weeks) / 136000, world["all"]["saving"])
    assert audit["exact_forecast_files"] == 3 and audit["weekly_wins"] == 12
    assert score["advance"] and score["saving_ci95"] == audit["paired_ci"] and audit["paired_ci"][0] > 0
    official = load("../evidence/judge.json")["overall"]
    assert official["n"] == 136000 and round(official["mae"], 3) == 8.589
    print(f"Official sealed MAE = {official['mae']:.3f} minutes")
    for group, row in score["pooled"].items():
        assert row["n"] == sum(w[group]["n"] for w in worlds)
        for model in ("release", "candidate"):
            same(sum(w[group][model] * w[group]["n"] for w in worlds) / row["n"], row[model])
        same(row["release"] - row["candidate"], row["saving"])
        same(100 * row["saving"] / row["release"], row["relative_pc"])
        assert row["saving"] >= (.02 if group == "all" else -.05)
        print(f"Secondary {group} ({row['n']:,}) comparator {row['release']:.4f}, spline {row['candidate']:.4f}")
    parity = load("supplement/parity_check.json")
    online = load("supplement/online.json")
    assert parity["rows"] == 136000 and parity["columns"] == 196
    assert max(parity["max_prediction_diff"], parity["max_feature_diff"]) <= 1e-5
    assert online[winner]["n"] == online["release"]["n"] == 154
    assert max(online[k]["max_abs_minutes"] for k in ("release", winner)) < 1e-5
    print("Verified provenance, selection, pooled scores and recorded engineering checks. No training.")


if __name__ == "__main__":
    check()
