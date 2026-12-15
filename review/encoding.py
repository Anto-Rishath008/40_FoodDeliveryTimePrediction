"""Compare the optimized quote encoder to the frozen batch path without labels."""

import hashlib
from pathlib import Path
import sys

import pandas as pd

import api
from features import matrix

source = Path("/snapshot.csv")
with source.open("rb") as stream:
    if hashlib.file_digest(stream, "sha256").hexdigest() != sys.argv[1]:
        raise ValueError("Replay feature drift")
total = 0
for frame in pd.read_csv(source, parse_dates=["accepted_at"], chunksize=10000):
    if "delivery_minutes" in frame:
        raise ValueError("Unexpected outcome")
    expected = matrix(frame).reset_index(drop=True)
    actual = pd.DataFrame([api.encode(row) for row in frame.to_dict("records")], dtype=float)
    pd.testing.assert_frame_equal(actual, expected, check_dtype=False, check_exact=True)
    total += len(frame)
if total != 136000:
    raise ValueError("Incomplete replay")
print("Scalar and frozen batch features identical for", total, "requests")
