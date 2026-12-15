"""Measure the actual two-row transaction, with forced rollback after each repetition."""

import json
from pathlib import Path
from statistics import median
from time import perf_counter

import psycopg
from ingest import Batch, apply_batch


if __name__ == "__main__":
    batch = Batch.model_validate_json(Path("review/batch.json").read_bytes())
    times = []
    with psycopg.connect(host="db", dbname="eta", user="postgres", autocommit=True) as conn:
        if conn.execute("SELECT count(*) FROM serving.orders").fetchone()[0] != 636000:
            raise ValueError("Use a fresh setup")
        for _ in range(6):
            with conn.transaction(force_rollback=True):
                start = perf_counter()
                if apply_batch(conn, batch) != "applied":
                    raise RuntimeError("Unclean feed")
                elapsed = (perf_counter() - start) * 1000
                if conn.execute("SELECT count(*) FROM serving.orders").fetchone()[0] != 636002:
                    raise RuntimeError("Update invisible to writer")
            times.append(round(elapsed, 3))
        if conn.execute("SELECT count(*) FROM serving.orders").fetchone()[0] != 636000:
            raise RuntimeError("Rollback failed")
    report = dict(events=len(batch.events), warm_ms=times[1:], median_ms=median(times[1:]))
    Path("/results/append.json").write_text(json.dumps(report) + "\n")
