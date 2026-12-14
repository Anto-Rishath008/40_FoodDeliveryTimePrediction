import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

CFG = json.loads(Path("protocol.json").read_text())
SEAL = json.loads(Path("seal.json").read_text())
ID, ETA = CFG["submission_columns"]
COMPARATORS = ["median", "mean", "ridge"]


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def align(frame, keys, values):
    if (list(frame) != [ID, *values] or not pd.api.types.is_integer_dtype(frame[ID])
            or not frame[ID].is_unique or not keys.is_unique or len(frame) != len(keys)
            or not frame[ID].isin(keys).all()):
        raise ValueError("Keys or schema mismatch")
    data = frame[values].to_numpy(dtype=float)
    if not np.isfinite(data).all() or not (data > 0).all():
        raise ValueError("Expected positive finite minutes")
    return frame.set_index(ID).loc[keys].reset_index()


def snapshots():
    frame = pd.read_csv("/features/replay.csv")
    frame["accepted_at"] = pd.to_datetime(frame.accepted_at, utc=True).dt.tz_convert("Asia/Kolkata")
    start = pd.Timestamp(CFG["day_zero_ist"], tz="Asia/Kolkata")
    day = (frame.accepted_at - start).dt.days
    a, b = CFG["festival_half_open_days"]
    if ("delivery_minutes" in frame or not frame[ID].is_unique
            or not frame.accepted_at.is_monotonic_increasing
            or not day.between(CFG["dev_days"], CFG["end_day"] - 1).all()):
        raise ValueError("Invalid replay")
    festive = day.between(a, b - 1)
    for name, mask in [("festival", festive), ("ordinary", ~festive)]:
        ids = frame[ID][mask].to_numpy(dtype="<i8")
        if hashlib.sha256(ids.tobytes()).hexdigest() != SEAL["slices"][name]["keys"]:
            raise ValueError("Membership changed")
    return frame, festive
