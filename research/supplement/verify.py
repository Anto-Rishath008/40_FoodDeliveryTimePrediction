"""Offline review of the supplement. Only the standard library is needed."""
import hashlib
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT/"research"


def load(p):
    return json.loads((LAB/p).read_text())


def check():
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    manifest = ROOT/"MANIFEST.json"
    if manifest.exists():
        m = json.loads(manifest.read_text())
        for path,digest in m["sha256"].items():
            assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
        print("Checked",len(m["sha256"]),"packaged files at",m["source"])
    d = load("development.json")
    s = load("secondary_results.json")
    lock = load("predictions.lock.json")
    checks = load("supplement/verification.json")
    eligible = []
    full = d["complete"]
    base = full["release"]
    weights = [v["validation"] for v in load("parity.json")["folds"].values()]
    for k,r in full.items():
        assert abs(statistics.fmean(r["fold"],weights=weights)-r["mae"])<1e-9
        gains = [a-b for a,b in zip(base["fold"],r["fold"])]
        if (base["mae"]-r["mae"]>=.02 and min(gains)>=-.02 and sum(g>0 for g in gains)>=3
                and all(v["mae"]-base["slices"][c]["mae"]<=.1 for c,v in r["slices"].items())):
            eligible.append(k)
    limit = min(full[k]["mae"] for k in eligible)+.002
    winner = min((k for k in eligible if full[k]["mae"]<=limit),key=lambda k:full[k]["predict_s"])
    assert d["choice"]["selected"]==winner==s["candidate"]
    release = "6c6f8fa1f921a1a945eeaf0744518a0820daa17d"
    assert lock["parent"]==release and len(s["worlds"])==len(lock["worlds"])==3
    for i,w in enumerate(s["worlds"],1):
        key = f"eta-secondary-v1/{release}/{i}".encode()
        assert int(hashlib.sha256(key).hexdigest()[:8],16)==lock["worlds"][str(i)]["seed"]
        assert w["all"]["saving"]>0 and w["all"]["n"]==136000
    assert checks["exact_forecast_files"]==3 and checks["weekly_wins"]==12
    assert s["advance"] and s["saving_ci95"]==checks["paired_ci"] and s["saving_ci95"][0]>0
    for slice_name,r in s["pooled"].items():
        assert r["n"]==sum(w[slice_name]["n"] for w in s["worlds"])
        for model in ("release","candidate"):
            value = sum(w[slice_name][model]*w[slice_name]["n"] for w in s["worlds"])/r["n"]
            assert abs(value-r[model])<1e-9
        assert abs(r["release"]-r["candidate"]-r["saving"])<1e-9
        assert r["saving"]>=(.02 if slice_name=="all" else -.05)
        print(slice_name,r["n"],round(r["release"],5),round(r["candidate"],5))
    parity = load("supplement/parity_check.json")
    online = load("supplement/online.json")
    assert parity["rows"]==136000 and parity["columns"]==196
    assert max(parity["max_prediction_diff"],parity["max_feature_diff"])<=1e-5
    assert online[winner]["n"]==online["release"]["n"]==154
    assert max(online[k]["max_abs_minutes"] for k in ("release",winner))<1e-5
    print("Recorded checks passed. This command does not refit models or run PostgreSQL.")


if __name__=="__main__":
    check()
