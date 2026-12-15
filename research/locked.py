"""Exactly two recipes, with completed training targets and quote-only future data."""
from data import FIELDS, ROOT, TARGET, baseline_features, seconds, split
from additive import Robust, features
from context import enriched
from pressure import demand
from experiment import release
from time import perf_counter
import json
import numpy as np
import pandas as pd

NAME = "spline_relative"


def benchmark(model, x):
    samples = []
    for i in range(61):
        row = x.iloc[i:i+1]
        start = perf_counter()
        model.predict(row)
        if i:
            samples.append(1000 * (perf_counter()-start))
    return dict(single_ms_p50=float(np.median(samples)), single_ms_p95=float(np.quantile(samples,.95)))


def predict(train, future, origin, bench=False):
    assert list(train) == FIELDS+[TARGET] and list(future) == FIELDS
    assert seconds(train).max() < origin * 86400 <= seconds(future).min()
    df = pd.concat([train[FIELDS], future], ignore_index=True)
    assert df.order_id.is_unique and df.accepted_at.is_monotonic_increasing
    t = seconds(df)
    y = train[TARGET].to_numpy()
    tr, va = split(t,y,origin)
    assert np.array_equal(va, np.arange(len(train),len(df)))
    assert (t[tr] * 1000 + np.rint(y[tr]*60000) < origin*86400000).all()
    audit = dict(fit=len(tr), embargo=len(train)-len(tr), n=len(va))
    result = pd.DataFrame({"order_id": future.order_id.to_numpy()})
    start = perf_counter()
    base = baseline_features(df)
    audit["base_features_s"] = perf_counter()-start
    start = perf_counter()
    x = features(NAME, base, enriched(df), demand(df))
    audit["extra_features_s"] = perf_counter()-start
    audit["candidate_columns"] = len(x.columns)
    for key, model, inputs in [("release", release(),base),(NAME,Robust(NAME),x)]:
        xt, xv = inputs.iloc[tr], inputs.iloc[va]
        start = perf_counter()
        model.fit(xt, y[tr])
        fit = perf_counter()-start
        start = perf_counter()
        estimates = model.predict(xv).clip(.01)
        predict_s = perf_counter()-start
        assert len(estimates)==len(va) and np.isfinite(estimates).all()
        result[key] = estimates
        audit[key] = dict(fit_s=fit, batch_s=predict_s)
        if bench:
            audit[key].update(benchmark(model,xv))
    return result, audit


def selection():
    from choose import choose
    r = json.loads((ROOT / "research/development.json").read_text())
    assert r["choice"] == choose(r["complete"])
    assert r["choice"]["selected"] == NAME and r["choice"]["passed"]
    return r["choice"]
