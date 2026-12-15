"""Demand by completed intervals. History includes only counts from past quotes."""
from data import FIELDS, WORK, dev, seconds
import numpy as np
import pandas as pd


def demand(df):
    assert list(df) == FIELDS
    t = seconds(df)
    z = df.zone.to_numpy()
    a = {}
    for mins in (5, 15, 30):
        slot = t // (60 * mins)
        bins = np.bincount(slot * 12 + z, minlength=(slot.max()+1) * 12).reshape(-1, 12)
        lag = 8 if mins == 15 else 4
        table = np.pad(bins, ((lag,0),(0,0)))
        for i in range(1, lag+1):
            a[f"n{mins}_{i}"] = table[slot + lag - i, z]
    a["prev_hour"] = sum(a[f"n15_{i}"] for i in range(1,5))
    a["prev_half"] = a["n15_1"] + a["n15_2"]
    a["prev_slow"] = sum(a[f"n15_{i}"] * .75**(i-1) for i in range(1,9))
    a["prev_fast"] = sum(a[f"n15_{i}"] * .45**(i-1) for i in range(1,9))
    return pd.DataFrame(a, dtype=np.float32)


if __name__ == "__main__":
    demand(dev()[FIELDS]).to_parquet(WORK / "pressure.parquet")
