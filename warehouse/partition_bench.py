"""Measure date pruning on identical, disposable quote histories. No holdout labels."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import time

import psycopg

from bench import measure, ROOT
from replay import COLUMNS, SEAL


def relations(plan):
    names = {plan["Relation Name"]} if "Relation Name" in plan else set()
    for child in plan.get("Plans", []):
        names.update(relations(child))
    return names


def benchmark(conn):
    conn.execute("SET TIME ZONE 'UTC'")
    conn.execute(f"CREATE TEMP TABLE flat AS SELECT {COLUMNS} FROM public.orders")
    with Path("/quotes/orders.csv").open("rb") as quotes:
        if hashlib.file_digest(quotes, "sha256").hexdigest() != SEAL["files"]["quotes"]["sha256"]:
            raise ValueError("Quote digest mismatch")
        quotes.seek(0)
        with conn.cursor().copy("COPY flat FROM STDIN WITH (FORMAT csv, HEADER MATCH)") as sink:
            while block := quotes.read(1 << 20):
                sink.write(block)
    t0 = time.monotonic()
    conn.execute((ROOT / "partitions.sql").read_text())
    report = dict(setup_seconds=round(time.monotonic() - t0, 3),
                  server=conn.execute("SHOW server_version").fetchone()[0])
    cfg = json.loads(Path("protocol.json").read_text())
    zero = datetime.fromisoformat(cfg["day_zero_ist"]).replace(tzinfo=timezone(timedelta(hours=5, minutes=30)))
    a, b = cfg["festival_half_open_days"]
    params = dict(start=zero + timedelta(days=a), end=zero + timedelta(days=b))
    report["params"] = {k: v.isoformat() for k, v in params.items()}
    by_month = dict(conn.execute("""
        SELECT tableoid::regclass::text, count(*) FROM monthly GROUP BY tableoid ORDER BY tableoid
    """).fetchall())
    report["month_counts"] = by_month
    if len(by_month) != 5:
        raise RuntimeError("Missing month")
    baseline = None
    for table in ("flat", "monthly"):
        n, unique = conn.execute(f"SELECT count(*), count(DISTINCT order_id) FROM {table}").fetchone()
        if n != unique or n != cfg["dev_orders"] + cfg["test_orders"]:
            raise ValueError("Invalid history")
        query = (ROOT / "festival.sql").read_text().format(table=table)
        evidence, rows = measure(conn, query, params)
        scanned = sorted(relations(evidence["median_plan"]["Plan"]))
        if table == "monthly" and (scanned != ["hist_may"] or rows != baseline):
            raise RuntimeError(f"Pruning or result mismatch {scanned}")
        baseline = rows
        if sum(row[1] for row in rows) != SEAL["slices"]["festival"]["count"]:
            raise RuntimeError("Wrong festival membership")
        report[table] = dict(**evidence, relations=scanned, n=n)
        print(table, n, scanned, evidence["median_ms"], "ms")
    report["identical_zone_counts"] = True
    Path("/features/partitions.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    with psycopg.connect(host="db", dbname="eta", user="postgres", connect_timeout=10) as conn:
        benchmark(conn)
