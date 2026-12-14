"""Offline training job. No test mounts, DB access, generator or network."""
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from features import CAT, NUM, raw

CFG = json.loads(Path("protocol.json").read_text())
START = pd.Timestamp(CFG["day_zero_ist"], tz="Asia/Kolkata")
OUT = Path("/models")
DATA = Path("/input/orders.csv")


def isolate():
    forbidden = ["/app/synth", "/protected", "/quotes", "/app/.git", "/var/run/docker.sock",
                 "/input/protected", "/output", "/devdata", "/app/.work"]
    if (os.getuid() == 0 or any(Path(p).exists() for p in forbidden)
            or set(os.listdir("/sys/class/net")) != {"lo"}
            or set(os.environ) & {"PGPASSWORD", "POSTGRES_PASSWORD", "READER_PASSWORD"}
            or {p.name for p in DATA.parent.iterdir()} != {"orders.csv"}):
        raise RuntimeError("Fit isolation failed")
    try:
        with DATA.open("ab"):
            pass
    except OSError:
        return
    raise RuntimeError("Mutable input")


def folds(frame, origin):
    at = frame.accepted_at
    done = at + pd.to_timedelta((frame.delivery_minutes * 60000).round(), unit="ms")
    cut = START + pd.Timedelta(days=origin)
    end = cut + pd.Timedelta(days=CFG["validation_days"])
    train = (at < cut) & (done < cut)
    eligible = (at >= cut) & (at < end)
    valid = eligible & (done < end)
    counts = dict(train=int(train.sum()), pending_train=int((at < cut).sum() - train.sum()),
                  validation=int(valid.sum()), pending_validation=int(eligible.sum() - valid.sum()))
    return train, valid, counts


def regression():
    numeric = make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler())
    design = ColumnTransformer([("numbers", numeric, NUM),
                                ("categorical", OneHotEncoder(handle_unknown="ignore"), CAT)])
    return make_pipeline(design, Ridge(alpha=10, solver="lsqr", tol=1e-6))


def baseline(frame):
    x, y = raw(frame), frame.delivery_minutes
    results = []
    for origin in CFG["origins"]:
        tr, va, counts = folds(frame, origin)
        labels = y[tr].to_numpy()
        ridge = regression().fit(x[tr], labels)
        predictions = {"median": np.median(labels), "mean": np.mean(labels),
                       "ridge": ridge.predict(x[va]).clip(.01)}
        scores = {k: float(np.abs(y[va] - p).mean()) for k, p in predictions.items()}
        results.append({"origin": origin, **counts, "mae": scores})
    pooled = {k: np.average([r["mae"][k] for r in results],
                            weights=[r["validation"] for r in results]) for k in scores}
    return dict(folds=results, pooled=pooled)


def inspect(frame):
    obs = frame.delivery_minutes
    bins = frame.groupby([frame.distance_km.round(), frame.prep_minutes.round()]).delivery_minutes
    return dict(missing=frame.isna().sum().to_dict(),
                percentiles=frame[NUM + ["delivery_minutes"]].quantile([.01, .5, .95, .99]).to_dict(),
                conditional_sd_minutes=float(bins.std().median()),
                over_60=float((obs.dropna() > 60).mean()),
                recurring_merchants=int(frame.merchant_id.duplicated().sum()),
                tied_times=int(frame.accepted_at.duplicated().sum()),
                missing_prep_by_load=frame.prep_minutes.isna().groupby(frame.active_orders).mean().to_dict(),
                traffic=frame.traffic.value_counts().to_dict())


def main(stage):
    start = time.monotonic()
    isolate()
    frame = pd.read_csv(DATA)
    frame["accepted_at"] = pd.to_datetime(frame.accepted_at, utc=True)
    horizon = CFG["dev_days" if stage in ("confirm", "refit") else "confirmation_origin"]
    if (frame.accepted_at.max() >= START + pd.Timedelta(days=horizon)
            or frame.accepted_at.min() < START
            or not frame.order_id.is_unique or not frame.accepted_at.is_monotonic_increasing):
        raise ValueError("Unexpected population")
    if stage in ("confirm", "refit"):
        from refit import confirm, final
        action = confirm if stage == "confirm" else final
        result = action(frame, folds, CFG, regression)
    elif stage == "compare":
        from trees import compare
        result = compare(frame, folds, CFG)
    else:
        result = {"inspect": inspect, "baseline": baseline}[stage](frame)
    with DATA.open("rb") as stream:
        result.update(rows=len(frame), input_sha256=hashlib.file_digest(stream, "sha256").hexdigest(),
                      elapsed_s=round(time.monotonic() - start, 3),
                      peak_mib=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024),
                      isolation="nonroot, loopback only, read-only dev input, no DB credentials or test mount")
    report = json.dumps(result, indent=2, allow_nan=False) + "\n"
    print(report)
    (OUT / f"{stage}.json").write_text(report)


if __name__ == "__main__":
    main(sys.argv[1])
