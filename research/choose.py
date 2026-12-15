"""Apply the preregistered rule to all complete designs."""
from data import ORIGINS, ROOT, WORK, dump
import json
import numpy as np


def choose(results):
    base = results["release"]
    accepted = []
    other = []
    for key, r in results.items():
        assert r["origins"] == list(ORIGINS) and r["n"] == base["n"]
        assert all(s["n"] == base["slices"][k]["n"] for k,s in r["slices"].items())
        if key == "release":
            continue
        diff = np.asarray(base["fold"]) - r["fold"]
        other.append(key)
        if (base["mae"] - r["mae"] >= .02 and sum(diff > 0) >= 3 and diff.min() >= -.02 and
                all(s["mae"] - base["slices"][k]["mae"] <= .1 for k,s in r["slices"].items())):
            accepted.append(key)
    best = min(accepted or other, key=lambda k: results[k]["mae"])
    ties = [k for k in accepted if results[k]["mae"] <= results[best]["mae"] + .002]
    winner = min(ties, key=lambda k: results[k]["predict_s"]) if ties else best
    return dict(eligible=accepted, lowest=best, within_margin=ties, selected=winner, passed=bool(accepted))


def main():
    full, screens = {}, {}
    for path in sorted(WORK.glob("*.json")):
        r = json.loads(path.read_text())
        if "origins" in r:
            (full if len(r["origins"]) == 4 else screens)[r["name"]] = r
    choice = choose(full)
    print(choice)
    dump(ROOT / "research/development.json", dict(choice=choice, complete=full, screening=screens))


if __name__ == "__main__":
    main()
