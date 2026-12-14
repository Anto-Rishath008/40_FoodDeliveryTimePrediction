"""Install and check a monitoring query without changing any frozen evaluator input."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import psycopg

from bench import measure, ROOT

QUERY = "SELECT * FROM public.zone_pressure(%(zone)s::smallint, %(at)s::timestamptz)"


def install(conn, benchmark):
    conn.execute("SET LOCAL lock_timeout='5s'")
    conn.execute((ROOT / "pressure.sql").read_text())
    params = {"zone": 6, "at": datetime(2025, 4, 26, 14, 30, tzinfo=timezone.utc)}
    if benchmark:
        size = conn.execute("SELECT count(*) FROM orders").fetchone()[0]
        if size != 500000:
            raise RuntimeError("Expected full development history")
        # A savepoint restores the pre-existing index. No production DDL required to install.
        with conn.transaction(force_rollback=True):
            conn.execute("DROP INDEX zone_accepted_idx")
            before, baseline = measure(conn, QUERY, params)
        after, indexed = measure(conn, QUERY, params)
        if baseline != indexed:
            raise RuntimeError("Pressure measurements changed")
        report = dict(rows=size, zone=params["zone"], at=params["at"].isoformat(),
                      before=before, after=after, identical_results=True)
        Path("/export/pressure.json").write_text(json.dumps(report, indent=2) + "\n")
        print("pressure medians (ms)", before["median_ms"], after["median_ms"])
    conn.execute("SET LOCAL ROLE eta_reader")
    snapshot = conn.execute(QUERY, params).fetchone()
    zone = conn.execute((ROOT / "live_zone.sql").read_text(), params).fetchone()
    if (snapshot[:2] != (zone[0], zone[1] - zone[0]) or not 0 <= snapshot[3] <= snapshot[2] <= zone[1]
            or not 0 <= snapshot[4] <= zone[1]):
        raise RuntimeError("Pressure function disagrees with live query")
    print("Reader sees last 15m, prior 45m, traffic reports, gridlock reports, missing prep", snapshot)


if __name__ == "__main__":
    with psycopg.connect(host="db", dbname="eta", user="postgres", connect_timeout=10) as conn:
        install(conn, "bench" in sys.argv)
