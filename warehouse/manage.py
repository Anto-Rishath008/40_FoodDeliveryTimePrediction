"""PostgreSQL admin job. Mounts only the verified development CSV."""
import hashlib
import json
import os
import sys
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parent
SEAL = json.loads(Path("seal.json").read_text())
CFG = json.loads(Path("protocol.json").read_text())
TRAIN = Path("/export/train")
RAW = Path("/devdata/orders.csv")


def read(name):
    return (ROOT / name).read_text()


def load(conn):
    expected = SEAL["files"]["dev"]
    with RAW.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != expected["sha256"]:
            raise ValueError("Unverified dev input")
        source.seek(0)
        # The DB belongs to this checkout. Transactional replacement on explicit setup.
        conn.execute("DROP TABLE IF EXISTS orders")
        conn.execute(read("schema.sql"))
        with conn.cursor().copy("COPY orders FROM STDIN WITH (FORMAT csv, HEADER MATCH)") as sink:
            while block := source.read(1 << 20):
                sink.write(block)
    summary = conn.execute("""
        SELECT count(*), min(accepted_at), max(accepted_at), count(DISTINCT order_id)
        FROM orders
    """).fetchone()
    n, first, last, unique = summary
    if (n != unique or n != expected["count"] or first.isoformat() != expected["first"]
            or last.isoformat() != expected["last"]):
        raise RuntimeError(f"Development load mismatch {summary}")
    conn.execute("ANALYZE orders")
    print("Reconciled", summary)
    # Exercise real constraints and roll back the intentionally bad change.
    for stmt, error in [
        ("UPDATE orders SET rating=6 WHERE order_id=(SELECT min(order_id) FROM orders)",
         psycopg.errors.CheckViolation),
        ("INSERT INTO orders SELECT * FROM orders LIMIT 1", psycopg.errors.UniqueViolation),
    ]:
        try:
            with conn.transaction():
                conn.execute(stmt)
        except error:
            print("Rejected", error.__name__)
        else:
            raise RuntimeError("Database accepted invalid input")


def export(conn, stage):
    days = CFG["dev_days"] if stage == "final" else CFG["confirmation_origin"]
    # Bound the source to keep confirmation off the tuning mount. Pending rows
    # contribute snapshots to later windows but no label at this origin.
    query = """
        SELECT order_id, accepted_at, zone, merchant_id, distance_km, prep_minutes,
               weather, traffic, rating, active_orders, vehicle,
               CASE WHEN accepted_at + delivery_minutes * interval '1 minute' < %(end)s
                    THEN delivery_minutes END AS delivery_minutes
        FROM orders WHERE accepted_at < %(end)s
        ORDER BY accepted_at, order_id
    """
    end = conn.execute("SELECT %s::timestamptz - %s * interval '1 day'",
                       (SEAL["cutoff"], CFG["dev_days"] - days)).fetchone()[0]
    if stage != "baseline":
        conn.execute("""
            CREATE TEMP VIEW snapshots AS
            SELECT order_id, accepted_at, zone, merchant_id, distance_km, prep_minutes,
                   weather, traffic, rating, active_orders, vehicle
            FROM orders
        """)
        windows = read("windows.sql").replace("FROM snapshots AS s",
                                              "FROM (SELECT * FROM snapshots WHERE accepted_at < %(end)s) AS s")
        query = f"""
            SELECT features.*,
                   CASE WHEN o.accepted_at + o.delivery_minutes * interval '1 minute' < %(end)s
                        THEN o.delivery_minutes END AS delivery_minutes
            FROM ({windows}) features JOIN orders o USING (order_id)
            ORDER BY features.accepted_at, features.order_id
        """
    TRAIN.mkdir(exist_ok=True)
    with conn.cursor().copy(f"COPY ({query}) TO STDOUT WITH (FORMAT csv, HEADER)", {"end": end}) as source:
        with (TRAIN / "orders.csv").open("wb") as dest:
            for block in source:
                dest.write(block)
    print("Export through", end, stage)


if __name__ == "__main__":
    task = sys.argv[1]
    with psycopg.connect(host="db", dbname="eta", user="postgres", connect_timeout=10) as conn:
        conn.execute("SET TIME ZONE 'UTC'")
        if task == "load":
            load(conn)
            export(conn, "baseline")
        elif task in ("features", "final"):
            from checks import check
            check(conn)
            export(conn, task)
        elif task in ("migrate", "bench"):
            if task == "bench":
                from bench import benchmark
                benchmark(conn)
            else:
                conn.execute(read("indexes.sql"))
            conn.execute("SELECT set_config('eta.reader_password', %s, true)", (os.environ["READER_PASSWORD"],))
            conn.execute(read("reader.sql"))
            if conn.execute("SELECT has_column_privilege('eta_reader','orders','delivery_minutes','SELECT')").fetchone()[0]:
                raise RuntimeError("Reader has target access")
        elif task == "check":
            from checks import check
            check(conn)
        else:
            raise ValueError(task)
