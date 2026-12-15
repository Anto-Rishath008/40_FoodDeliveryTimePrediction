"""Publish the quote-only serving projection after fitting. Never enters a fit or score."""
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import sys

import psycopg

from bench import ROOT, measure
from replay import COLUMNS, SEAL

CFG = json.loads(Path("protocol.json").read_text())
START = datetime.fromisoformat(SEAL["cutoff"])
END = START + timedelta(days=CFG["end_day"] - CFG["dev_days"])
SIZE = CFG["dev_orders"] + CFG["test_orders"]
ZONE, MERCHANT = [(ROOT / f"live_{name}.sql").read_text() for name in ("zone", "merchant")]


def reset(conn):
    # Only objects owned by this runner. No CASCADE or changes to public.orders.
    legacy = conn.execute("SELECT to_regclass('serving.base') IS NULL").fetchone()[0]
    if legacy:
        conn.execute("DROP MATERIALIZED VIEW IF EXISTS serving.orders")
    else:
        conn.execute("DROP VIEW IF EXISTS serving.orders")
        conn.execute("DROP MATERIALIZED VIEW serving.base")
    conn.execute("DROP TABLE IF EXISTS serving.feed, serving.clock")
    conn.execute("DROP SCHEMA IF EXISTS serving")


def install(conn):
    conn.execute((ROOT / "serving.sql").read_text())
    conn.execute(f"CREATE TEMP TABLE later AS SELECT {COLUMNS} FROM public.orders WITH NO DATA")
    with Path("/quotes/orders.csv").open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != SEAL["files"]["quotes"]["sha256"]:
            raise ValueError("Wrong quote source")
        source.seek(0)
        with conn.cursor().copy("COPY later FROM STDIN WITH (FORMAT csv, HEADER MATCH)") as copy:
            while block := source.read(1 << 20):
                copy.write(block)
    n = conn.execute("""
        INSERT INTO serving.feed
        SELECT order_id, accepted_at, zone, merchant_id, prep_minutes, traffic
        FROM later WHERE accepted_at >= %s AND accepted_at < %s
    """, (START, END)).rowcount
    if n != CFG["test_orders"] or conn.execute(
            "SELECT 1 FROM serving.feed JOIN public.orders USING (order_id) LIMIT 1").fetchone():
        raise ValueError("Wrong count or key overlap")
    conn.execute("INSERT INTO serving.clock (complete_before) VALUES (%s)", (END,))
    if conn.execute("SELECT count(*) FROM serving.orders").fetchone()[0] != SIZE:
        raise RuntimeError("Incomplete projection")
    conn.execute("ANALYZE serving.base, serving.feed")


def plans(conn, benchmark):
    report = {"rows": SIZE}
    if benchmark:
        at, zone, merchant = conn.execute("""
            SELECT accepted_at, zone, merchant_id FROM serving.feed
            WHERE accepted_at >= '2025-05-12 20:00+05:30' ORDER BY accepted_at, order_id LIMIT 1
        """).fetchone()
        params = {"at": at, "zone": zone, "merchant_id": merchant}
        report["params"] = {**params, "at": at.isoformat()}
    conn.execute("SET LOCAL search_path TO pg_catalog, serving, pg_temp")
    results = {}
    for phase in ("before", "after"):
        if phase == "after":
            for name in ("base", "feed"):
                conn.execute(f"CREATE INDEX {name}_zone ON serving.{name} (zone, accepted_at)")
                conn.execute(f"CREATE INDEX {name}_merchant ON serving.{name} (merchant_id, accepted_at)")
            conn.execute("ANALYZE serving.base, serving.feed")
            report["index_bytes"] = dict(conn.execute("""
                SELECT indexname, pg_relation_size(('serving.' || indexname)::regclass)
                FROM pg_indexes WHERE schemaname = 'serving' ORDER BY indexname
            """).fetchall())
        if benchmark:
            report[phase] = {}
            for name, query in [("zone", ZONE), ("merchant", MERCHANT)]:
                stats, rows = measure(conn, query, params)
                if rows != results.setdefault(name, rows):
                    raise RuntimeError("Index changed results")
                report[phase][name] = stats
                print("serving", phase, name, stats["median_ms"], "ms")
    conn.execute("SET LOCAL search_path TO public")
    return report


def parity(conn):
    """Run both actual parameterized statements at every replay instant."""
    expected = json.loads(Path("evidence/receipt.json").read_text())
    with Path("/features/replay.csv").open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != expected["replay"]:
            raise ValueError("Unverified reference")
        source.seek(0)
        conn.execute("""
            CREATE TEMP TABLE reference AS
            SELECT later.*, 0::bigint arrivals_15, 0::bigint arrivals_60,
                   NULL::numeric recent_prep, NULL::numeric busy_share,
                   NULL::numeric usual_prep, 0::bigint merchant_volume FROM later WITH NO DATA
        """)
        with conn.cursor().copy("COPY reference FROM STDIN WITH (FORMAT csv, HEADER MATCH)") as copy:
            while block := source.read(1 << 20):
                copy.write(block)
    conn.execute("ANALYZE reference")
    # Substitute identifiers only, never request data.
    columns = {"at": "r.accepted_at", "zone": "r.zone", "merchant_id": "r.merchant_id"}
    sql = f"""
        SELECT count(*), count(*) FILTER (WHERE
          (r.arrivals_15,r.arrivals_60,r.recent_prep,r.busy_share,r.usual_prep,r.merchant_volume)
          IS DISTINCT FROM
          (z.arrivals_15,z.arrivals_60,z.recent_prep,z.busy_share,m.usual_prep,m.merchant_volume))
        FROM pg_temp.reference r
        CROSS JOIN LATERAL ({ZONE % columns}) z
        CROSS JOIN LATERAL ({MERCHANT % columns}) m
    """
    counts = {}
    for schema in ("public", "serving"):
        conn.execute(f"SET LOCAL search_path TO pg_catalog, {schema}, pg_temp")
        n, differences = conn.execute(sql, prepare=False).fetchone()
        counts[schema] = dict(rows=n, mismatches=differences)
        print(schema, counts[schema])
        if n != CFG["test_orders"] or (schema == "serving" and differences):
            raise RuntimeError("Serving parity failed")
    conn.execute("SET LOCAL search_path TO public")
    return counts


def check_refresh(conn):
    from ingest import Batch, apply_batch

    batch = Batch.model_validate_json(Path("review/batch.json").read_bytes())
    at = batch.events[0].accepted_at
    query = "SELECT count(*) FROM serving.orders WHERE accepted_at >= %s AND accepted_at < %s"
    with conn.transaction(force_rollback=True):
        assert apply_batch(conn, batch) == "applied"
        assert apply_batch(conn, batch) == "already applied"
        assert conn.execute(query, (END, at)).fetchone()[0] == 0
        assert conn.execute(query, (END, batch.complete_before)).fetchone()[0] == 2
        for error, event in [(ValueError, batch.events[0]),
                             (psycopg.errors.UniqueViolation, batch.events[0].model_copy(
                                 update={"accepted_at": batch.complete_before}))]:
            try:
                with conn.transaction():
                    apply_batch(conn, Batch(complete_before=batch.complete_before + timedelta(days=1),
                                            events=[event]))
            except error:
                pass
            else:
                raise RuntimeError("Late or duplicate arrival accepted")
        assert conn.execute("SELECT complete_before FROM serving.clock").fetchone()[0] == batch.complete_before
    assert conn.execute("SELECT complete_before FROM serving.clock").fetchone()[0] == END
    assert conn.execute(query, (END, batch.complete_before)).fetchone()[0] == 0
    print("Append, idempotency, exclusive boundary, late row, duplicate and rollback passed")


def concurrent_read(writer):
    """After publication, exercise real lock contention without committing an arrival."""
    from ingest import Batch, apply_batch

    batch = Batch.model_validate_json(Path("review/batch.json").read_bytes())
    with writer.transaction(force_rollback=True), psycopg.connect(
            host="db", dbname="eta", user="postgres", connect_timeout=5, autocommit=True) as peer:
        assert apply_batch(writer, batch) == "applied"
        with peer.transaction():
            peer.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            peer.execute("SET LOCAL ROLE eta_reader")
            peer.execute("SET LOCAL statement_timeout = '1s'")
            assert peer.execute("SELECT complete_before FROM serving.clock").fetchone()[0] == END
            assert peer.execute("SELECT count(*) FROM serving.orders WHERE accepted_at >= %s",
                                (END,)).fetchone()[0] == 0
        try:
            with peer.transaction():
                peer.execute("SET LOCAL lock_timeout='200ms'")
                peer.execute("SELECT complete_before FROM serving.clock FOR UPDATE")
        except psycopg.errors.LockNotAvailable:
            pass
        else:
            raise RuntimeError("Concurrent writer bypassed the watermark lock")
    print("Reader saw consistent prior history during write, competing writer blocked, transaction rolled back")


def publish(conn, benchmark):
    conn.execute("SET LOCAL TIME ZONE 'UTC'")
    install(conn)
    report = plans(conn, benchmark)
    if benchmark:
        report["lookup_parity"] = parity(conn)
        check_refresh(conn)
        Path("/results/serving.json").write_text(json.dumps(report, indent=2) + "\n")
    conn.execute("SET LOCAL ROLE eta_reader")
    if (conn.execute("SELECT complete_before FROM serving.clock").fetchone()[0] != END
            or conn.execute("SELECT has_table_privilege('serving.feed','SELECT') OR "
                            "has_table_privilege('serving.base','SELECT') OR "
                            "has_table_privilege('serving.clock','UPDATE') OR "
                            "has_column_privilege('public.orders','delivery_minutes','SELECT')").fetchone()[0]
            or not conn.execute("SELECT 1 FROM serving.orders LIMIT 1").fetchone()):
        raise RuntimeError("Broken serving permissions or watermark")
    print("Published", SIZE, "quote snapshots before", END.isoformat())


if __name__ == "__main__":
    with psycopg.connect(host="db", dbname="eta", user="postgres", connect_timeout=10) as db:
        if sys.argv[1] == "reset":
            reset(db)
        else:
            publish(db, sys.argv[1] == "verify")
            if sys.argv[1] == "verify":
                db.commit()
                concurrent_read(db)
