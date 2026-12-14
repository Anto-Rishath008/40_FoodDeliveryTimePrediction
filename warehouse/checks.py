from datetime import datetime, timezone
from pathlib import Path

from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parent


def check(conn):
    # Test against scratch tables, including a row exactly on each inclusive left edge.
    with conn.transaction(force_rollback=True):
        conn.execute("""
            CREATE TEMP TABLE orders AS SELECT * FROM public.orders WITH NO DATA;
            INSERT INTO orders (order_id, accepted_at, zone, merchant_id, prep_minutes, traffic)
            SELECT i, '2025-03-01T00:00Z'::timestamptz + delta, 0, 1, i * 10, 'heavy'
            FROM (VALUES (1, interval '-7 days'), (2, interval '-1 hour'),
                         (3, interval '-15 minutes'), (4, interval '-1 microsecond'),
                         (5, interval '0 seconds'), (6, interval '0 seconds'),
                         (7, interval '1 second')) t(i,delta);
            CREATE TEMP VIEW snapshots AS
                SELECT order_id, accepted_at, zone, merchant_id, prep_minutes, traffic FROM orders
        """)
        sql = (ROOT / "windows.sql").read_text()
        with conn.cursor(row_factory=dict_row) as cur:
            def window():
                return cur.execute(f"SELECT * FROM ({sql}) w WHERE order_id=5").fetchone()

            before = window()
            assert (before["arrivals_15"], before["arrivals_60"], before["recent_prep"],
                    before["usual_prep"], before["merchant_volume"]) == (2, 3, 30, 25, 4)
            cur.execute("UPDATE orders SET delivery_minutes=1, prep_minutes=70 WHERE order_id>=5")
            after = window()
            assert all(after[k] == before[k] for k in before if k != "prep_minutes")
            cur.execute("UPDATE orders SET prep_minutes=50 WHERE order_id=2")
            assert window()["recent_prep"] == 40
            params = dict(at=datetime(2025, 3, 1, tzinfo=timezone.utc), zone=0, merchant_id=1)
            for name in ("zone", "merchant"):
                query = (ROOT / f"live_{name}.sql").read_text()
                actual = cur.execute(query, params).fetchone()
                expected = window()
                assert all(expected[k] == v for k, v in actual.items())
            assert cur.execute((ROOT / "live_zone.sql").read_text(), dict(params, zone=1)).fetchone()[
                "arrivals_60"] == 0
    print("SQL boundaries, future mutation, empty history and real live/batch parity passed")
