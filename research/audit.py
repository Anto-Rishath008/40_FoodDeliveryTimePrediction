"""Verify Git chronology and recorded statistics without loading any evaluation rows."""
import hashlib
import json
from pathlib import Path
import subprocess
import numpy as np

LAB = Path(__file__).resolve().parent
PARENT = "6c6f8fa1f921a1a945eeaf0744518a0820daa17d"
PROTOCOL = "4654df644bda61620095b2ef510f8c6bdde43cab"
RECORD = "9564e5a1ed2cd61750fe60694ff8c18c4900da4e"


def git(*args):
    return subprocess.check_output(["git",*args], cwd=LAB.parent,text=True).strip()


def load(key):
    return json.loads((LAB/(key+".json")).read_text())


def same(a,b):
    np.testing.assert_allclose(a,b,rtol=0,atol=1e-9)


def verify():
    if not __debug__:
        raise RuntimeError("Run without Python optimization")
    dev, parity = load("development"), load("parity")
    lock, score = load("predictions.lock"), load("secondary_results")
    freeze, receipt = lock["frozen"],score["lock_commit"]
    assert lock["parent"]==PARENT
    for old,new in [(PARENT,PROTOCOL),(PROTOCOL,freeze),(freeze,receipt),(receipt,RECORD)]:
        assert git("rev-parse",new+"^")==old
    assert git("diff","--name-only",PARENT,PROTOCOL)=="research/PROTOCOL.md"
    assert git("diff","--name-only",freeze,receipt)=="research/predictions.lock.json"
    assert git("diff","--name-only",receipt,RECORD)=="research/secondary_results.json"
    assert not git("diff","--name-only",PROTOCOL,"--","research/PROTOCOL.md")
    paths = git("ls-tree","-r","--name-only",RECORD,"--","research").splitlines()
    assert not git("diff","--name-only",RECORD,"--",*paths)
    assert all(p.startswith("research/") for p in git("diff","--name-only",PARENT,"HEAD").splitlines())
    assert not sum(parity["mismatches"].values()) and parity["rows"]==500000
    weights = [parity["folds"][str(day)]["validation"] for day in [56,70,84,98]]
    full = dev["complete"]
    incumbent = full["release"]
    valid = []
    for name,r in full.items():
        assert r["n"]==sum(weights) and r["origins"]==[56,70,84,98]
        same(np.average(r["fold"],weights=weights),r["mae"])
        gap = np.subtract(incumbent["fold"],r["fold"])
        if (incumbent["mae"]-r["mae"]>=.02 and np.count_nonzero(gap>0)>=3 and gap.min()>=-.02
                and max(v["mae"]-incumbent["slices"][k]["mae"] for k,v in r["slices"].items())<=.1):
            valid.append(name)
    lowest = min(full[k]["mae"] for k in valid)
    winner = min((k for k in valid if full[k]["mae"]<=lowest+.002),key=lambda k:full[k]["predict_s"])
    assert winner==score["candidate"]==dev["choice"]["selected"]
    worlds, pooled = score["worlds"],score["pooled"]
    assert len(worlds)==len(lock["worlds"])==3
    for i,w in enumerate(worlds,1):
        info = lock["worlds"][str(i)]
        tag = "eta-secondary-v1/%s/%s"%(PARENT,i)
        assert info["seed"]==int(hashlib.sha256(tag.encode("ascii")).hexdigest()[:8],16)
        assert info["audit"]["fit"]+info["audit"]["embargo"]==500000
        assert info["audit"]["n"]==w["all"]["n"]==136000
        assert w["ordinary"]["n"]+w["festival"]["n"]==136000
        assert w["all"]["saving"]>0
        for k in ("release","candidate"):
            same(sum(w[g][k]*w[g]["n"] for g in ("ordinary","festival"))/136000,w["all"][k])
    for key,row in pooled.items():
        assert row["n"]==sum(w[key]["n"] for w in worlds)
        for k in ("release","candidate"):
            same(sum(w[key][k]*w[key]["n"] for w in worlds)/row["n"],row[k])
        same(row["release"]-row["candidate"],row["saving"])
        same(100*row["saving"]/row["release"],row["relative_pc"])
    weeks = np.array(score["week_sums_counts"])
    assert weeks.shape==(3,4,2)
    for i,w in enumerate(worlds):
        assert weeks[i,:,1].sum()==136000 and weeks[i,2,1]==w["festival"]["n"]
        same(weeks[i,:,0].sum()/136000,w["all"]["saving"])
        same(weeks[i,2,0]/weeks[i,2,1],w["festival"]["saving"])
    # Recalculate via an alternate resampling implementation on the 12 published blocks.
    draws = np.random.default_rng(41971).integers(0,4,(10000,12)) + np.repeat([0,4,8],4)
    reps = np.take(weeks.reshape(12,2),draws,axis=0).sum(axis=1)
    ci = np.percentile(reps[:,0]/reps[:,1],[2.5,97.5])
    same(ci,score["saving_ci95"])
    assert ci[0]>0 and pooled["all"]["saving"]>=.02 and score["advance"]
    assert min(pooled[k]["saving"] for k in ("ordinary","festival"))>=-.05
    print("Verified chronology, frozen code, development gate, three seeds, weighted scores, paired interval and advancement.")
    print("Weekly wins",int((weeks[:,:,0]>0).sum()),"of 12")
    print("Festival fraction of net savings",weeks[:,2,0].sum()/weeks[:,:,0].sum())


if __name__ == "__main__":
    verify()
