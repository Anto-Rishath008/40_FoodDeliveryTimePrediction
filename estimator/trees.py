"""Predeclared development search. Keep identical feature order across serving paths."""
import time

from lightgbm import LGBMRegressor
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

from features import matrix

DEFAULT = dict(steps=160, leaves=31, minimum=80, rate=.085)
SEARCH = [
    dict(steps=300, leaves=15, minimum=120, rate=.075),
    dict(steps=260, leaves=31, minimum=140, rate=.065),
    dict(steps=195, leaves=55, minimum=100, rate=.075),
]


def create(family, settings, seed):
    common = dict(learning_rate=settings["rate"], min_samples_leaf=settings["minimum"], random_state=seed)
    if family == "lightgbm":
        return LGBMRegressor(objective="regression_l1", n_estimators=settings["steps"],
                             num_leaves=settings["leaves"], deterministic=True, force_col_wise=True,
                             verbosity=-1, n_jobs=8, **common)
    if family == "hist":
        return HistGradientBoostingRegressor(loss="absolute_error", max_iter=settings["steps"],
                                             max_leaf_nodes=settings["leaves"], early_stopping=False,
                                             categorical_features=None, **common)
    raise ValueError(family)


def compare(frame, folds, cfg):
    y = frame.delivery_minutes
    x = matrix(frame)
    blocks = [folds(frame, t) for t in cfg["origins"]]
    runs = {}

    def evaluate(name, family, params, mode="all"):
        start = time.monotonic()
        features = x if mode == "all" else matrix(frame, mode)
        losses = []
        for tr, va, _ in blocks:
            model = create(family, params, cfg["fit_seed"]).fit(features[tr], y[tr])
            pred = model.predict(features[va]).clip(.01)
            losses.append(np.abs(y[va].to_numpy() - pred))
        runs[name] = dict(family=family, params=params, features=mode,
                          mae=float(np.concatenate(losses).mean()), by_fold=[a.mean() for a in losses],
                          seconds=round(time.monotonic() - start, 2))
        print(name, runs[name], flush=True)

    for family in ("lightgbm", "hist"):
        evaluate(family, family, DEFAULT)
    winner = min(runs, key=lambda k: runs[k]["mae"])
    for i, settings in enumerate(SEARCH):
        evaluate(f"tuned_{i}", winner, settings)
    best = min(runs, key=lambda k: runs[k]["mae"])
    base, challenger = runs[winner], runs[best]
    if (base["mae"] - challenger["mae"] < .01 or
            sum(a < b for a, b in zip(challenger["by_fold"], base["by_fold"])) < 2):
        best = winner
    for mode in ("raw", "calendar", "zone"):
        evaluate(mode, winner, runs[best]["params"], mode)
    # Prefer a smaller feature set if it is within 0.01 minute of the best.
    finalists = ["raw", "calendar", "zone", best]
    limit = min(runs[k]["mae"] for k in finalists) + .01
    selected = next(k for k in finalists if runs[k]["mae"] <= limit)
    return dict(runs=runs, selected=selected, counts=[b[2] for b in blocks],
                fit_seed=cfg["fit_seed"], columns=matrix(frame, runs[selected]["features"]).columns.tolist())
