"""Paired single-order timings in the service image. No network requests or timing of SQL."""

import hashlib
from pathlib import Path
import json
from statistics import median
import sys
from time import perf_counter_ns

import pandas as pd

import api
from refit import selected


def measure(bundle, inputs):
    cases = list(inputs)
    durations = {"batch_code": [], "scalar": [], "scalar_explained": []}
    for i, row in enumerate(cases[:8] + cases):
        results = {}
        for k in list(durations) if i % 2 else list(reversed(durations)):
            start = perf_counter_ns()
            if k == "batch_code":
                minutes = selected(bundle, pd.DataFrame([row]))[0]
            else:
                minutes, _ = api.infer(bundle, row, k == "scalar_explained")
            elapsed = (perf_counter_ns() - start) / 1e6
            results[k] = minutes
            if i >= 8:
                durations[k].append(elapsed)
        if len(set(results.values())) != 1:
            raise RuntimeError("Timing paths gave different estimates")
    if len(cases) != 112:
        raise ValueError("Incomplete timing sample")
    return {
        k: dict(n=len(v), median_ms=round(median(v), 4), p95_ms=round(sorted(v)[106], 4))
        for k, v in durations.items()
    }


def examples():
    source = Path("/snapshot.csv")
    with source.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != sys.argv[1]:
            raise ValueError("Wrong input")
    data = pd.read_csv(source, parse_dates=["accepted_at"])
    block = data.accepted_at.dt.tz_convert("Asia/Kolkata").dt.floor("6h")
    frame = data.loc[~block.duplicated()].drop(columns="order_id")
    return frame.astype(object).where(frame.notna(), None).to_dict("records")


if __name__ == "__main__":
    bundle, version = api.load_model()
    result = dict(bundle=version, paths=measure(bundle, examples()))
    Path("/results/latency.json").write_text(json.dumps(result, indent=2) + "\n")
