"""Weights are fixed prior to running each combination."""
from data import WORK
import numpy as np

BLENDS = {"mix_equal": ("net_full","spline")}


def blend(name, day, base, tr, va, y):
    parts = BLENDS[name]
    values, train_s, predict_s = [], 0., 0.
    for part in parts:
        with np.load(WORK / f"{part}-{day}.npz") as saved:
            assert np.array_equal(va, saved["ix"])
            values.append(saved["pred"])
            train_s += float(saved["training"])
            predict_s += float(saved["predict"])
    from time import perf_counter
    start = perf_counter()
    pred = np.mean(values, axis=0)
    return pred, train_s, predict_s + perf_counter() - start
