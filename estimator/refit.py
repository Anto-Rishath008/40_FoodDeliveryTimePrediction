"""Apply a committed selection without feedback from the confirmation period."""
import hashlib
import json
import pickle
from pathlib import Path

import numpy as np

from features import matrix, raw
from trees import create

CHOICE = Path(__file__).with_name("choice.json")


def train_bundle(frame, regression, seed):
    choice = json.loads(CHOICE.read_text())
    spec = choice["runs"][choice["selected"]]
    tree = create(spec["family"], spec["params"], seed)
    y = frame.delivery_minutes
    x = matrix(frame, spec["features"])
    if x.columns.tolist() != choice["columns"] or y.isna().any():
        raise ValueError("Wrong model inputs")
    tree.fit(x, y)
    ridge = regression().fit(raw(frame), y)
    return dict(tree=tree, ridge=ridge, median=float(y.median()), mean=float(y.mean()),
                features=spec["features"], columns=choice["columns"])


def selected(bundle, frame):
    x = matrix(frame, bundle["features"])
    if x.columns.tolist() != bundle["columns"]:
        raise ValueError("Feature drift")
    estimates = bundle["tree"].predict(x).clip(.01)
    if not np.isfinite(estimates).all():
        raise ValueError("Non-finite prediction")
    return estimates


def predict_all(bundle, frame):
    return dict(median=bundle["median"], mean=bundle["mean"],
                ridge=bundle["ridge"].predict(raw(frame)).clip(.01),
                selected=selected(bundle, frame))


def confirm(frame, folds, cfg, regression):
    tr, va, counts = folds(frame, cfg["confirmation_origin"])
    bundle = train_bundle(frame[tr], regression, cfg["fit_seed"])
    sample = frame[va].reset_index(drop=True)
    y = sample.delivery_minutes.to_numpy()
    predictions = predict_all(bundle, sample)
    scores = {k: np.abs(y - p).mean() for k, p in predictions.items()}
    err = predictions["selected"] - y
    # Group columns sharing a source to preserve valid one-hot patterns.
    rng = np.random.default_rng(cfg["bootstrap_seed"])
    subset = rng.choice(len(y), min(20000, len(y)), replace=False)
    x = matrix(sample.iloc[subset], bundle["features"]).reset_index(drop=True)
    importance = {}
    for key in ("distance_km", "prep_minutes", "traffic", "vehicle", "weather", "active_orders",
                "rating", "zone", "calendar", "zone_history", "merchant_history"):
        groups = {"calendar": ["hour", "weekday", "weekend", "peak"],
                  "zone_history": ["arrivals_15", "arrivals_60", "busy_share", "recent_prep"],
                  "merchant_history": ["usual_prep", "merchant_volume"]}
        columns = [c for c in x if c in groups.get(key, []) or c == key or c.startswith(key + "_")]
        if columns:
            perturbed = x.copy()
            perturbed[columns] = x[columns].to_numpy()[rng.permutation(len(x))]
            pred = bundle["tree"].predict(perturbed).clip(.01)
            importance[key] = np.abs(y[subset] - pred).mean() - np.abs(err[subset]).mean()
    return dict(counts=counts, mae=scores, signed=err.mean(), p90=np.quantile(np.abs(err), .9),
                under_10=(err < -10).mean(), permutation_mae_increase=importance, sample=len(subset))


def final(frame, folds, cfg, regression):
    tr, _, counts = folds(frame, cfg["dev_days"])
    bundle = train_bundle(frame[tr], regression, cfg["fit_seed"])
    payload = pickle.dumps(bundle, protocol=5)
    Path("/models/bundle.pkl").write_bytes(payload)
    return dict(counts=counts, sha256=hashlib.sha256(payload).hexdigest(),
                choice_sha256=hashlib.sha256(CHOICE.read_bytes()).hexdigest())
