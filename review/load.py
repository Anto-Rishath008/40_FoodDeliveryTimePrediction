"""Loopback baseline and repeatable paired checks. Requires a full, unused verify checkout."""

import csv
from concurrent.futures import ThreadPoolExecutor
import json
import math
from pathlib import Path
from statistics import median
import sys
from time import perf_counter
from urllib.request import Request, urlopen

from parity import samples

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run  # noqa: E402


def bench(base, workers, pairs):
    def quote(pair):
        payload, expected = pair
        request = Request(base + "/predict", data=payload, headers={"Content-Type": "application/json"})
        start = perf_counter()
        with urlopen(request, timeout=15) as r:
            minutes = json.load(r)["predicted_delivery_minutes"]
        if f"{minutes:.6f}" != expected:
            raise ValueError("Prediction drift")
        return 1000 * (perf_counter() - start)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(quote, pairs[:8]))
        start = perf_counter()
        times = sorted(pool.map(quote, pairs * 2))
        wall = perf_counter() - start
    return dict(
        clients=workers,
        n=len(times),
        median_ms=round(median(times), 2),
        p95_ms=round(times[math.ceil(0.95 * len(times)) - 1], 2),
        per_second=round(len(times) / wall, 2),
    )


if __name__ == "__main__":
    run.audit()
    base = "http://127.0.0.1:" + str(run.published_port())
    with urlopen(base + "/version", timeout=10) as response:
        version = json.load(response)
    if version["commit_sha"] != run.git("rev-parse", "HEAD"):
        raise ValueError("Unexpected running version")
    with Path("predictions.csv").open(newline="") as stream:
        expected = {r["order_id"]: r["predicted_delivery_minutes"] for r in csv.DictReader(stream)}
    pairs = [(json.dumps(q).encode(), expected[k]) for k, q in samples()]
    if len(pairs) != 112:
        raise ValueError("Incomplete sample")
    report = dict(version=version, http=[bench(base, k, pairs) for k in (1, 8)])
    run.job("publication", "python", "warehouse/append_cost.py")
    report["ingest"] = json.loads((run.WORK / "serving/append.json").read_text())
    run.compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "-v",
        f"{ROOT / 'review/latency.py'}:/app/latency.py:ro",
        "-v",
        f"{run.WORK / 'features/replay.csv'}:/snapshot.csv:ro",
        "-v",
        f"{run.WORK / 'serving'}:/results",
        "api",
        "python",
        "latency.py",
        json.loads(Path("evidence/receipt.json").read_text())["replay"],
    )
    report["inference"] = json.loads((run.WORK / "serving/latency.json").read_text())
    (run.WORK / "serving/load.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)
