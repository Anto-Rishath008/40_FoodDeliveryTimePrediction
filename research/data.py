"""Strictly prior quote statistics. No database or original holdout dependency."""
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / ".work"
sys.path.insert(0, str(ROOT / "estimator"))
for key in ("MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[key] = "8"

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from features import matrix, HISTORY  # noqa: E402

PARENT = "6c6f8fa1f921a1a945eeaf0744518a0820daa17d"
DEV_SHA = "6050f4979a09c1ce94e6239642380cc718be877d0cf7b3fd0167ee29269e37b8"
START = pd.Timestamp("2025-01-06", tz="Asia/Kolkata")
ORIGINS = (56, 70, 84, 98)
FIELDS = "order_id accepted_at zone merchant_id distance_km prep_minutes weather traffic rating active_orders vehicle".split()
TARGET = "delivery_minutes"


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n", newline="\n")


def read(path, labeled=True):
    df = pd.read_csv(path, parse_dates=["accepted_at"])
    assert list(df) == FIELDS + ([TARGET] if labeled else [])
    assert df.order_id.is_unique and df.accepted_at.is_monotonic_increasing
    if labeled:
        assert df[TARGET].between(.01, 9999).all()
    return df


def seconds(df):
    return ((df.accepted_at - START) // pd.Timedelta(seconds=1)).to_numpy(np.int64)


def split(t, y, day):
    cut = day * 86400
    ix = np.flatnonzero(t < cut)
    assert len(y) >= len(ix)
    fit = ix[t[ix] * 1000 + np.rint(y[ix] * 60000) < cut * 1000]
    valid = np.flatnonzero((t >= cut) & (t < cut + (28 if day == 112 else 14) * 86400))
    return fit, valid


class Prior:
    """Prefix differences within sorted groups. searchsorted(left) excludes *all* timestamp ties."""
    def __init__(self, t, groups):
        assert (np.diff(t) >= 0).all() and t.min() >= 0 and t.max() < 200 * 86400
        self.key = groups.astype(np.int64) * (400 * 86400) + t
        self.order = np.argsort(self.key, kind="stable")
        self.sorted = self.key[self.order]
        self.hi = self.sorted.searchsorted(self.key)
        self.lo = self.hi

    def window(self, duration):
        self.lo = self.sorted.searchsorted(self.key - duration)
        return self.hi - self.lo

    def total(self, x):
        acc = np.empty(len(x) + 1, dtype=np.float64)
        acc[0] = 0
        np.cumsum(x[self.order], out=acc[1:], dtype=np.float64)
        return acc[self.hi] - acc[self.lo]

    def mean(self, x, sql_scale=None):
        n = self.total(np.isfinite(x))
        sm = self.total(np.nan_to_num(x) if not sql_scale else np.nan_to_num(np.rint(x * sql_scale)))
        den = np.where(n > 0, n, np.nan)
        if sql_scale:
            # PostgreSQL numeric round for nonnegative integral scaled values.
            return np.floor((2 * sm * (10000 // sql_scale) + n) / (2 * den)) / 10000
        return sm / den


def baseline_features(df):
    assert list(df) == FIELDS
    t = seconds(df)
    z = Prior(t, df.zone.to_numpy())
    m = Prior(t, df.merchant_id.to_numpy())
    prep = df.prep_minutes.to_numpy()
    busy = df.traffic.map(dict(heavy=1, gridlock=1, light=0, steady=0)).to_numpy(float)
    s = df.copy()
    s["arrivals_15"] = z.window(900)
    s["arrivals_60"] = z.window(3600)
    s["recent_prep"] = z.mean(prep, 100)
    s["busy_share"] = z.mean(busy, 1)
    s["merchant_volume"] = m.window(7 * 86400)
    s["usual_prep"] = m.mean(prep, 100)
    return matrix(s)


def dev():
    path = WORK / "dev.csv"
    assert sha(path) == DEV_SHA
    df = read(path)
    assert len(df) == 500000 and seconds(df).max() < 112 * 86400
    return df


if __name__ == "__main__":
    from time import perf_counter
    df = dev()
    a = perf_counter()
    x = baseline_features(df[FIELDS])
    elapsed = perf_counter() - a
    sql = pd.read_csv(sys.argv[1], usecols=["order_id"] + HISTORY)
    assert df.order_id.equals(sql.order_id)
    mismatches = {c: int((~np.isclose(x[c], sql[c], equal_nan=True, atol=1e-10, rtol=0)).sum()) for c in HISTORY}
    print(mismatches, elapsed)
    assert not sum(mismatches.values())
    x.to_parquet(WORK / "baseline.parquet")
    t, y = seconds(df), df[TARGET].to_numpy()
    checks = {}
    for day in ORIGINS:
        tr, va = split(t, y, day)
        checks[day] = dict(train=len(tr), pending=int((t < day * 86400).sum()) - len(tr), validation=len(va))
    dump(ROOT / "research/parity.json", dict(dev=sha(WORK / "dev.csv"), sql=sha(Path(sys.argv[1])),
         rows=len(x), ties=int(df.accepted_at.duplicated().sum()), mismatches=mismatches, folds=checks,
         elapsed=elapsed))
