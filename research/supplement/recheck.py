"""Standalone replay of the three previously scored synthetic replications only."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT/"research"
sys.path[:0] = [str(LAB), str(ROOT/"synth"), str(ROOT)]
from data import FIELDS, TARGET, baseline_features, read, sha, dump  # noqa: E402

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import psutil  # noqa: E402

OUT = ROOT/".work"/"independent"
PARENT = "6c6f8fa1f921a1a945eeaf0744518a0820daa17d"
NAME = "spline_relative"
LOCK = json.loads((LAB/"predictions.lock.json").read_text())
RECORD = json.loads((LAB/"secondary_results.json").read_text())
CFG = json.loads((ROOT/"protocol.json").read_text())
START = pd.Timestamp(CFG["day_zero_ist"],tz="Asia/Kolkata")
CUT = START+pd.Timedelta(days=112)


def seed(i):
    return int(hashlib.sha256(f"eta-secondary-v1/{PARENT}/{i}".encode("ascii")).hexdigest()[:8],16)


def generate():
    from split import generate as simulate, partition
    assert LOCK["parent"]==PARENT
    assert len({CFG["seed"],seed(1),seed(2),seed(3)})==4
    OUT.mkdir(parents=True,exist_ok=True)
    for i in (1,2,3):
        info = LOCK["worlds"][str(i)]
        assert seed(i)==info["seed"] and seed(i)!=CFG["seed"]
        cfg = dict(CFG,seed=seed(i))
        parts = partition(simulate(cfg),cfg)
        for key,frame in zip(("train","future","target"),parts):
            dest = OUT/f"{i}-{key}.csv"
            frame.to_csv(dest,index=False,lineterminator="\n",date_format="%Y-%m-%dT%H:%M:%SZ",
                         float_format="%.2f",na_rep="")
            assert sha(dest)==info[key], (i,key)
        print("Regenerated three matching input digests for trial",i,flush=True)


def inputs(i):
    for key in ("train","future"):
        assert sha(OUT/f"{i}-{key}.csv")==LOCK["worlds"][str(i)][key]
    train = read(OUT/f"{i}-train.csv")
    future = read(OUT/f"{i}-future.csv",False)
    assert train.accepted_at.min()>=START and train.accepted_at.max()<CUT<=future.accepted_at.min()
    assert future.accepted_at.max()<CUT+pd.Timedelta(days=28)
    assert len(train)==500000 and len(future)==136000
    assert not train.order_id.isin(future.order_id).any()
    done = train.accepted_at+pd.to_timedelta((train[TARGET]*60000).round(),unit="ms")
    ix = np.flatnonzero((done<CUT).to_numpy())
    assert len(ix)==LOCK["worlds"][str(i)]["audit"]["fit"]
    quotes = pd.concat([train[FIELDS],future],ignore_index=True)
    assert quotes.accepted_at.dt.microsecond.eq(0).all()
    return quotes,ix,train[TARGET].to_numpy()[ix]


def fit(i):
    from trees import create
    from additive import Robust,features
    from context import enriched
    from pressure import demand
    q,ix,y = inputs(i)
    out = pd.DataFrame({"order_id":q.order_id.to_numpy()[500000:]})
    choice = json.loads((ROOT/"estimator/choice.json").read_text())
    spec = choice["runs"][choice["selected"]]
    assert choice["fit_seed"]==CFG["fit_seed"] and spec["features"]=="all"
    timing = dict(trial=i,mature=len(ix))
    t = perf_counter()
    b = baseline_features(q)
    assert list(b)==choice["columns"]
    timing["baseline_features_s"] = perf_counter()-t
    for key in ("release",NAME):
        if key=="release":
            x = b
            model = create(spec["family"],spec["params"],CFG["fit_seed"])
        else:
            t = perf_counter()
            x = features(NAME,b,enriched(q),demand(q))
            timing["additional_features_s"] = perf_counter()-t
            model = Robust(NAME)
        xt,xv = x.iloc[ix],x.iloc[500000:]
        t = perf_counter()
        model.fit(xt,y)
        training = perf_counter()-t
        t = perf_counter()
        out[key] = model.predict(xv).clip(.01)
        timing[key] = dict(train_s=training,batch_s=perf_counter()-t)
        assert np.isfinite(out[key]).all()
        if key==NAME and i==1:
            np.savez(OUT/"spline.npz",coef=model.coef,intercept=model.intercept,columns=np.array(list(x)))
        del xt,xv
    path = OUT/f"{i}-pred.csv"
    out.to_csv(path,index=False,lineterminator="\n")
    timing["forecast_hash_exact"] = sha(path)==LOCK["worlds"][str(i)]["forecast"]
    m = psutil.Process().memory_info()
    timing["peak_working_set_mib"] = round(m.peak_wset/2**20,1) if hasattr(m,"peak_wset") else None
    dump(OUT/f"{i}-cost.json",timing)
    print(timing,flush=True)


def check():
    # No read of secondary targets until all six prediction series have been written.
    assert all((OUT/f"{i}-pred.csv").is_file() for i in (1,2,3))
    totals,blocks,costs = [],[],[]
    for i in (1,2,3):
        costs.append(json.loads((OUT/f"{i}-cost.json").read_text()))
        for key in ("target","future","train"):
            assert sha(OUT/f"{i}-{key}.csv")==LOCK["worlds"][str(i)][key]
        test = read(OUT/f"{i}-future.csv",False)
        target = pd.read_csv(OUT/f"{i}-target.csv")
        pred = pd.read_csv(OUT/f"{i}-pred.csv")
        assert test.order_id.equals(pred.order_id) and target.order_id.equals(pred.order_id)
        week = ((test.accepted_at-CUT).dt.days//7).to_numpy()
        loss = np.abs(pred[["release",NAME]].to_numpy()-target[TARGET].to_numpy()[:,None])
        for k,idx in (("all",week>=0),("ordinary",week!=2),("festival",week==2)):
            r = RECORD["worlds"][i-1][k]
            assert idx.sum()==r["n"]
            np.testing.assert_allclose(loss[idx].mean(0),[r["release"],r["candidate"]],atol=1e-8,rtol=0)
        blocks.append([[float((loss[week==w,0]-loss[week==w,1]).sum()),int((week==w).sum())] for w in range(4)])
        totals.append(loss)
    blocks = np.asarray(blocks)
    np.testing.assert_allclose(blocks,RECORD["week_sums_counts"],rtol=0,atol=.001)
    mae = np.concatenate(totals).mean(0)
    visits = np.random.default_rng(41971).integers(0,4,(10000,12)) + np.repeat([0,4,8],4)
    sampled = blocks.reshape(-1,2)[visits].sum(1)
    interval = np.percentile(sampled[:,0]/sampled[:,1],[2.5,97.5])
    np.testing.assert_allclose(interval,RECORD["saving_ci95"],atol=1e-8,rtol=0)
    without = [np.delete(blocks,i,axis=0).sum((0,1)) for i in range(3)]
    result = dict(costs=costs,pooled_mae=mae.tolist(),paired_ci=interval.tolist(),
                  omit_one_world_savings=[float(s/n) for s,n in without],
                  weekly_wins=int((blocks[:,:,0]>0).sum()),
                  fraction_saving_festival=float(blocks[:,2,0].sum()/blocks[:,:,0].sum()),
                  exact_forecast_files=sum(sha(OUT/f"{i}-pred.csv")==LOCK["worlds"][str(i)]["forecast"] for i in (1,2,3)))
    dump(OUT/"verification.json",result)
    print(result)


if __name__=="__main__":
    if not __debug__:
        raise RuntimeError("Run with assertions enabled")
    if len(sys.argv)==1:
        for step in ("generate","1","2","3","check"):
            subprocess.run([sys.executable,"-u",__file__,step],check=True)
    elif sys.argv[1]=="generate":
        generate()
    elif sys.argv[1]=="check":
        check()
    elif sys.argv[1] in ("1","2","3"):
        fit(int(sys.argv[1]))
    else:
        raise ValueError("Unknown stage")
