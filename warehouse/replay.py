"""As-of, label-free holdout history. One temporary stream per connection."""
import hashlib
import json
from pathlib import Path

import psycopg

SEAL = json.loads(Path("seal.json").read_text())
COLUMNS = "order_id, accepted_at, zone, merchant_id, distance_km, prep_minutes, weather, traffic, rating, active_orders, vehicle"


def replay(conn):
    cutoff = SEAL["cutoff"]
    conn.execute("SET TIME ZONE 'UTC'")
    # At most seven days of development context are needed by any window.
    conn.execute(f"""
        CREATE TEMP TABLE snapshots AS SELECT {COLUMNS} FROM orders
        WHERE accepted_at >= %s::timestamptz - interval '7 days' AND accepted_at < %s
    """, (cutoff, cutoff))
    conn.execute("ALTER TABLE snapshots ADD PRIMARY KEY (order_id)")
    with Path("/quotes/orders.csv").open("rb") as quotes:
        if hashlib.file_digest(quotes, "sha256").hexdigest() != SEAL["files"]["quotes"]["sha256"]:
            raise ValueError("Quote hash mismatch")
        quotes.seek(0)
        with conn.cursor().copy("COPY snapshots FROM STDIN WITH (FORMAT csv, HEADER MATCH)") as sink:
            while block := quotes.read(1 << 20):
                sink.write(block)
    windows = Path("warehouse/windows.sql").read_text()
    query = f"SELECT * FROM ({windows}) w WHERE accepted_at >= %s ORDER BY accepted_at, order_id"
    with conn.cursor().copy(f"COPY ({query}) TO STDOUT WITH (FORMAT csv, HEADER)", (cutoff,)) as source:
        with Path("/features/replay.csv").open("wb") as out:
            for block in source:
                out.write(block)


if __name__ == "__main__":
    with psycopg.connect(host="db", dbname="eta", user="postgres", connect_timeout=10) as conn:
        replay(conn)
