"""Optional author-side check of development predictions against the SQL export."""
from recheck import LAB, START, OUT, dump, sha
from pathlib import Path
import json
import sys

import pandas as pd
import numpy as np


def audit(cache,export):
    parity = json.loads((LAB/"parity.json").read_text())
    plan = json.loads((LAB/"development.json").read_text())
    assert sha(cache/"dev.csv")==parity["dev"] and sha(export)==parity["sql"]
    assert parity["dev"] in (LAB/"PROTOCOL.md").read_text()
    x = pd.read_csv(export,parse_dates=["accepted_at"])
    dev = pd.read_csv(cache/"dev.csv",parse_dates=["accepted_at"])
    y = dev.delivery_minutes.to_numpy()
    done = x.accepted_at+pd.to_timedelta((y*60000).round(),unit="ms")
    pending = done>=START+pd.Timedelta(days=112)
    expected = dev.copy()
    expected.loc[pending,"delivery_minutes"] = np.nan
    pd.testing.assert_frame_equal(expected,x[dev.columns],check_dtype=False)
    sensitivity = {}
    checked,seen = set(),set()
    max_diff = 0.
    for stage in ("complete","screening"):
        for key,result in plan[stage].items():
            parts,masks = [],[]
            for day,mae in zip(result["origins"],result["fold"],strict=True):
                cut = START+pd.Timedelta(days=day)
                tr = (x.accepted_at<cut)&(done<cut)
                ix = np.flatnonzero((x.accepted_at>=cut)&(x.accepted_at<cut+pd.Timedelta(days=14)))
                assert tr.sum()==parity["folds"][str(day)]["train"]
                with np.load(cache/f"{key}-{day}.npz") as stored:
                    assert np.array_equal(ix,stored["ix"])
                    pred = stored["pred"]
                err = abs(y[ix]-pred)
                np.testing.assert_allclose(mae,err.mean(),atol=1e-10,rtol=0)
                parts.append(err)
                z = x.iloc[ix]
                masks.append(dict(adverse=(z.traffic.eq("gridlock")|z.weather.eq("storm")).fillna(False).to_numpy(),
                                  busy=z.arrivals_60.to_numpy()>=x.arrivals_60[tr].quantile(.9),
                                  missing_prep=z.prep_minutes.isna().to_numpy()))
                checked.add((key,day))
                seen.update(ix.tolist())
            losses = np.concatenate(parts)
            if stage=="complete":
                sensitivity[key] = float(losses[~pending.to_numpy()[-len(losses):]].mean())
            max_diff = max(max_diff,abs(result["mae"]-losses.mean()))
            for k,sl in result["slices"].items():
                mask = np.concatenate([r[k] for r in masks])
                assert mask.sum()==sl["n"]
                max_diff = max(max_diff,abs(sl["mae"]-losses[mask].mean()))
    assert max_diff < 1e-10 and len(seen)==251496
    out = dict(unique_files=len(checked),distinct_validation_rows=len(seen),max_mae_diff=float(max_diff),
               sql_join_rows=len(dev),pending_sql_labels=int(pending.sum()),mature_only_mae=sensitivity,complete_runs=len(plan["complete"]),screen_records=len(plan["screening"]))
    print(out)
    dump(OUT/"development_check.json",out)


if __name__=="__main__":
    audit(Path(sys.argv[1]),Path(sys.argv[2]))
