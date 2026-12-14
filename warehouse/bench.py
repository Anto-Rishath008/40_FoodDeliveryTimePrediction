"""Measure the live statements with the ordinary planner on this checkout's DB."""
import json
from pathlib import Path
from statistics import median
import time

ROOT = Path(__file__).resolve().parent


def measure(conn, query, params):
    with conn.cursor() as cur:
        result = cur.execute(query, params).fetchall()
        plans = [cur.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + query, params,
                             prepare=False).fetchone()[0][0] for _ in range(7)]
    plans.sort(key=lambda plan: plan["Execution Time"])
    times = [p["Execution Time"] for p in plans]
    return {"warm_ms": times, "median_ms": median(times), "median_plan": plans[3]}, result


def benchmark(conn):
    # Isolated maintenance transaction. Restore indexes before committing.
    conn.execute("DROP INDEX IF EXISTS zone_accepted_idx, merchant_accepted_idx")
    conn.execute("ANALYZE orders")
    n = conn.execute("SELECT count(*) FROM orders").fetchone()[0]
    if n != 500000:
        raise ValueError("Wrong benchmark population")
    report = dict(rows=n, server=conn.execute("SHOW server_version").fetchone()[0],
                  settings=dict(conn.execute("""
                  SELECT name, setting FROM pg_settings WHERE name IN
                  ('shared_buffers','work_mem','max_parallel_workers_per_gather','random_page_cost')
                  """).fetchall()))
    # Use observed keys from the evening peak, with no outcome criteria.
    at, zone, merchant = conn.execute("""
        SELECT accepted_at, zone, merchant_id FROM orders
        WHERE accepted_at >= '2025-04-26 20:00+05:30'
        ORDER BY accepted_at, order_id LIMIT 1
    """).fetchone()
    params = {"at": at, "zone": zone, "merchant_id": merchant}
    report["params"] = {**params, "at": at.isoformat()}
    results = {}
    for phase in ("before", "after"):
        if phase == "after":
            t0 = time.monotonic()
            conn.execute((ROOT / "indexes.sql").read_text())
            report["build_seconds"] = round(time.monotonic() - t0, 3)
            report["index_bytes"] = dict(conn.execute("""
                SELECT indexname, pg_relation_size(indexname::regclass)
                FROM pg_indexes WHERE schemaname='public' AND tablename='orders'
            """).fetchall())
            conn.execute("ANALYZE orders")
        report[phase] = {}
        for kind in ("zone", "merchant"):
            query = (ROOT / f"live_{kind}.sql").read_text()
            stats, rows = measure(conn, query, params)
            report[phase][kind] = stats
            if rows != results.setdefault(kind, rows):
                raise RuntimeError("Index changed live result")
            print(phase, kind, stats["median_ms"], "ms")
    report["identical_results"] = True
    Path("/export/plans.json").write_text(json.dumps(report, indent=2) + "\n")
