"""Development-only runner. No paths to the original test population."""
from data import WORK, ORIGINS, ROOT, TARGET, dev, dump, seconds, split
import json
import sys
from time import perf_counter

import numpy as np
import pandas as pd
from trees import create


def release():
    choice = json.loads((ROOT / "estimator/choice.json").read_text())
    spec = choice["runs"][choice["selected"]]
    assert spec["features"] == "all"
    return create(spec["family"], spec["params"], choice["fit_seed"])


def fit_tree(name, x, y):
    if name.startswith("spline"):
        from additive import Robust
        return Robust(name).fit(x, y)
    if name == "release":
        return release().fit(x, y)
    from lightgbm import LGBMRegressor
    mode = name.split("_")[-1]
    params = dict(l1="regression_l1", l2="regression", huber="huber", fair="fair")[mode]
    return LGBMRegressor(n_estimators=320, learning_rate=.065, num_leaves=27, min_child_samples=170,
                         reg_lambda=2, objective=params, alpha=.86, fair_c=4, random_state=740,
                         n_jobs=8, deterministic=True, force_col_wise=True, verbosity=-1).fit(x, y)


def slices(base, tr, va):
    return {"adverse": ((base.traffic_gridlock + base.weather_storm).to_numpy()[va] > 0),
            "missing_prep": base.prep_minutes.isna().to_numpy()[va],
            "busy": base.arrivals_60.to_numpy()[va] >= np.quantile(base.arrivals_60.to_numpy()[tr], .9)}


def stats(errors, masks):
    e = np.concatenate(errors)
    result = dict(mae=float(np.abs(e).mean()), fold=[float(np.abs(f).mean()) for f in errors],
                  n=len(e), signed=float(e.mean()), p90=float(np.quantile(abs(e), .9)))
    result["slices"] = {}
    for key in masks[0]:
        m = np.concatenate([s[key] for s in masks])
        result["slices"][key] = dict(n=int(m.sum()), mae=float(np.abs(e[m]).mean()))
    return result


def design(name, base):
    if name.startswith("lag"):
        from context import context_design
        return pd.concat([context_design(name, base), pd.read_parquet(WORK / "pressure.parquet")], axis=1)
    if name.startswith("spline"):
        from additive import features
        return features(name, base, pd.read_parquet(WORK / "extra.parquet"), pd.read_parquet(WORK / "pressure.parquet"))
    if name.startswith("context"):
        from context import context_design
        return context_design(name, base)
    return base


def run(names, origins):
    df = dev()
    t, y = seconds(df), df[TARGET].to_numpy()
    base = pd.read_parquet(WORK / "baseline.parquet")
    for name in names:
        errors, masks, times = [], [], []
        x = design(name, base)
        for day in origins:
            tr, va = split(t, y, day)
            path = WORK / f"{name}-{day}.npz"
            if not path.exists():
                xt, xv = x.iloc[tr], x.iloc[va]
                st = perf_counter()
                if name == "median":
                    m = np.median(y[tr])
                    at = perf_counter()
                    pred = np.full(len(va), m)
                elif name.startswith("net"):
                    from neural import predict_net
                    pred, cost, lag = predict_net(name, base, tr, va, y[tr])
                elif name.startswith("mix"):
                    from blends import blend
                    pred, cost, lag = blend(name, day, base, tr, va, y[tr])
                else:
                    model = fit_tree(name, xt, y[tr])
                    at = perf_counter()
                    pred = model.predict(xv)
                if not name.startswith(("net", "mix")):
                    cost, lag = at - st, perf_counter() - at
                pred = np.maximum(pred, .01)
                assert np.isfinite(pred).all() and pred.shape == (len(va),)
                np.savez(path, ix=va, pred=pred, training=cost, predict=lag)
            with np.load(path) as saved:
                assert np.array_equal(va, saved["ix"])
                errors.append(saved["pred"] - y[va])
                times.append([float(saved["training"]), float(saved["predict"])])
            masks.append(slices(base, tr, va))
            print(name, day, np.round(abs(errors[-1]).mean(), 6), np.round(times[-1], 4), flush=True)
        result = stats(errors, masks)
        result.update(name=name, origins=list(origins), times=times, train_s=sum(a for a,b in times),
                      predict_s=sum(b for a,b in times))
        dump(WORK / (name + ("-screen" if len(origins) == 1 else "") + ".json"), result)
        print("pooled", name, round(result["mae"], 6), result["slices"], flush=True)


if __name__ == "__main__":
    run(sys.argv[2:], (84,) if sys.argv[1] == "screen" else ORIGINS)
