"""Three phase secondary challenge. Never touches an original future artifact."""
from data import ROOT, WORK, PARENT, TARGET, FIELDS, DEV_SHA, dump, read, seconds, sha
from locked import NAME, predict, selection
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

LAB = ROOT / "research"
TRIAL = WORK / "secondary"
LEDGER = LAB / "predictions.lock.json"
SCORE = LAB / "secondary_results.json"
WORLDS = (1,2,3)


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT,text=True).strip()


def seed(i):
    tag = f"eta-secondary-v1/{PARENT}/{i}".encode("ascii")
    return int.from_bytes(hashlib.sha256(tag).digest()[:4], "big")


def configuration():
    config = json.loads((ROOT / "protocol.json").read_text())
    assert len({seed(i) for i in WORLDS} | {config["seed"]}) == 4
    assert [config[k] for k in ("dev_orders","test_orders","dev_days","end_day","festival_half_open_days")] == [
        500000,136000,112,140,[126,133]]
    return config


def check_source():
    if not __debug__:
        raise RuntimeError("Run without Python optimization")
    assert git("rev-parse","--abbrev-ref","HEAD") != "main"
    assert not git("status","--porcelain","--untracked-files=all")
    assert not git("diff","--name-only",PARENT,"HEAD","--","synth","estimator","protocol.json")
    assert all(p.startswith("research/") for p in git("diff","--name-only",PARENT,"HEAD").splitlines())
    selection()
    configuration()


def generate():
    check_source()
    assert not TRIAL.exists() and not LEDGER.exists() and not SCORE.exists()
    sys.path.insert(0,str(ROOT/"synth"))
    from split import generate as draw, partition
    cfg = configuration()
    TRIAL.mkdir()
    manifest = dict(parent=PARENT, frozen=git("rev-parse","HEAD"), worlds={})
    for i in WORLDS:
        spec = dict(cfg,seed=seed(i))
        folder = TRIAL / str(i)
        folder.mkdir()
        history, quotes, labels, _ = partition(draw(spec),spec)
        assert list(history)==FIELDS+[TARGET] and list(quotes)==FIELDS and list(labels)==["order_id",TARGET]
        assert labels.order_id.equals(quotes.order_id)
        info = dict(seed=spec["seed"])
        for key,frame in (("train",history),("future",quotes),("target",labels)):
            path = folder / (key+".csv")
            frame.to_csv(path, index=False,lineterminator="\n", date_format="%Y-%m-%dT%H:%M:%SZ",
                         float_format="%.2f",na_rep="")
            info[key] = sha(path)
        assert info["train"] != DEV_SHA
        manifest["worlds"][str(i)] = info
        print("generated",i,len(history),len(quotes),flush=True)
    for key in ("train","future","target"):
        assert len({s[key] for s in manifest["worlds"].values()}) == 3
    dump(TRIAL / "manifest.json",manifest)


def forecast():
    check_source()
    assert not LEDGER.exists() and not SCORE.exists()
    path = TRIAL / "manifest.json"
    manifest = json.loads(path.read_text())
    assert git("rev-parse","HEAD") == manifest["frozen"]
    manifest["manifest_sha256"] = sha(path)
    for i in WORLDS:
        folder = TRIAL / str(i)
        info = manifest["worlds"][str(i)]
        assert info["seed"] == seed(i)
        train, future = folder/"train.csv", folder/"future.csv"
        assert sha(train)==info["train"] and sha(future)==info["future"]
        history, quotes = read(train), read(future,False)
        assert len(history)==500000 and len(quotes)==136000
        start = perf_counter()
        frame, audit = predict(history,quotes,112,bench=True)
        audit["wall_s"] = perf_counter()-start
        assert frame.order_id.equals(quotes.order_id)
        dest = folder / "forecast.csv"
        frame.to_csv(dest,index=False,lineterminator="\n")
        info.update(forecast=sha(dest),audit=audit)
        print("predicted",i,audit,flush=True)
    dump(LEDGER,manifest)


def summary(loss):
    first, second = loss.mean(axis=0)
    return dict(n=len(loss), release=float(first), candidate=float(second), saving=float(first-second),
                relative_pc=float(100*(first-second)/first))


def interval(blocks):
    # One row per world/week. Both models always receive identical block weights.
    rng = np.random.default_rng(41971)
    assert blocks.shape==(3,4,2) and (blocks[:,:,1]>0).all()
    sample = rng.integers(4,size=(10000,3,4))
    totals = blocks[np.arange(3)[None,:,None],sample].sum(axis=(1,2))
    return np.quantile(totals[:,0]/totals[:,1],[.025,.975]).tolist()


def passes(pooled, worlds, ci, dev_pass):
    return bool(dev_pass and pooled["all"]["saving"]>=.020 and ci[0]>0
                and all(w["all"]["saving"]>0 for w in worlds)
                and all(pooled[k]["saving"]>=-.05 for k in ("ordinary","festival")))


def score():
    check_source()
    assert not SCORE.exists() and LEDGER.is_file()
    lock = json.loads(LEDGER.read_text())
    assert git("diff","--name-only",lock["frozen"],"HEAD") == "research/predictions.lock.json"
    assert sha(TRIAL/"manifest.json")==lock["manifest_sha256"]
    manifest = json.loads((TRIAL/"manifest.json").read_text())
    assert manifest["frozen"]==lock["frozen"]
    # Validate every prediction and input receipt before reading any fresh target.
    for i in WORLDS:
        info = lock["worlds"][str(i)]
        assert info["seed"]==seed(i)
        for k,v in manifest["worlds"][str(i)].items():
            assert info[k]==v
        for key in ("train","future","forecast"):
            assert sha(TRIAL/str(i)/(key+".csv"))==info[key]
    pooled = {key:[] for key in ("all","ordinary","festival")}
    worlds, blocks = [], []
    for i in WORLDS:
        folder = TRIAL / str(i)
        target = folder/"target.csv"
        assert sha(target)==lock["worlds"][str(i)]["target"]
        future = read(folder/"future.csv",False)
        estimates = pd.read_csv(folder/"forecast.csv")
        truth = pd.read_csv(target)
        assert list(estimates)==["order_id","release",NAME] and list(truth)==["order_id",TARGET]
        assert future.order_id.equals(estimates.order_id) and future.order_id.equals(truth.order_id)
        assert truth[TARGET].between(.01,9999).all() and len(future)==136000
        pred = estimates[["release",NAME]].to_numpy()
        assert np.isfinite(pred).all() and (pred>=.01).all()
        loss = abs(pred-truth[TARGET].to_numpy()[:,None])
        day = seconds(future)//86400
        assert day.min()==112 and day.max()==139
        festival = (day>=126)&(day<133)
        record = {}
        for key, mask in (("all",day>=112),("ordinary",~festival),("festival",festival)):
            pooled[key].append(loss[mask])
            record[key] = summary(loss[mask])
        worlds.append(record)
        weeks = (day-112)//7
        blocks.append([[float((loss[weeks==w,0]-loss[weeks==w,1]).sum()),int(sum(weeks==w))]
                       for w in range(4)])
    results = {k:summary(np.concatenate(v)) for k,v in pooled.items()}
    ci = interval(np.asarray(blocks))
    out = dict(lock_commit=git("rev-parse","HEAD"), candidate=NAME, pooled=results, worlds=worlds,
               saving_ci95=ci, week_sums_counts=blocks, advance=passes(results,worlds,ci,selection()["passed"]))
    dump(SCORE,out)
    print(json.dumps(out,indent=2))


if __name__ == "__main__":
    {"generate":generate,"forecast":forecast,"score":score}[sys.argv[1]]()
