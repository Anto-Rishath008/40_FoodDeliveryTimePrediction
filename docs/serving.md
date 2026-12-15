# Serving release evidence

The [release checks](../review/acceptance.md) apply to serving. All three versions
use the same model digest. No accuracy credit comes from a faster response.
[Measurements](../review/performance.json) · [Planner output](../review/incremental.json)

## User-visible latency

| Version | Clients | Median ms | p95 ms | Requests/s |
|---|---:|---:|---:|---:|
| efd643d | 1 | 46.58 | 62.40 | 21.44 |
| Incremental history and scalar encoding, fresh connections | 1 | 30.16 | 64.01 | 28.46 |
| Same changes with bounded reuse | 1 | 15.98 | 33.06 | 56.20 |
| efd643d | 8 | 424.52 | 639.02 | 17.69 |
| Incremental history and scalar encoding, fresh connections | 8 | 82.80 | 119.27 | 93.06 |
| Same changes with bounded reuse | 8 | 73.69 | 105.00 | 106.39 |

The intermediate version missed the single-client p95 criterion. The final service
improved p95 by 47% and 84% respectively. It keeps up to eight reader connections,
opens them on demand, starts a fresh read-only repeatable-read transaction per quote
and discards failed connections. It returns 503 if no slot frees within one second.
Model calls serialize within this worker to limit contention across small tree calls.
No estimate or feature value is cached.

[Load probe](../review/load.py) used Windows loopback to Docker Desktop, 8 warmups
then 224 timed requests per client count (the [112 block sample](../review/parity.py)
twice). Every response matched the CSV to six decimals. Request timing covers HTTP
through JSON decoding on a new HTTP connection. The two client counts used the
same one-worker service. This was one local run per configuration at different times,
with possible host load variation. It cannot establish a production service level.

## What accounts for the change?

- [Paired inference](../review/latency.py) on the same 112 quoted inputs inside the
  service image alternated execution order. The prior one-row pandas feature path
  plus model took a median **17.367 ms**. The scalar encoder plus the same tree took
  **2.246 ms** (7.7× faster). Computing eligible scenarios in the same call measured
  2.174 ms. Small differences at this scale may be noise. SQL and HTTP are excluded.
  [Full replay](../review/encoding.py) checked every encoded column exactly on
  136,000 rows, with null equivalence. The frozen training encoder is unchanged.
- [Two-event update](../warehouse/append_cost.py) took a median **812.630 → 1.444 ms**.
  Five warm samples follow one warmup on a 636,000-row history. This times the validated
  batch inside a live transaction through its watermark update. It excludes container
  startup, connection, JSON parsing, transaction commit and rollback. Each run rolled
  back. A smaller batch no longer rebuilds the 636,000-row projection and its indexes.
- This trades one indexed read for two. In separate warm plan measurements, zone and
  merchant SQL medians were 0.041 and 0.031 ms, versus 0.028 and 0.025 ms in the
  [prior projection](../review/serving.json). [Both indexed branches](database.md)
  kept every replay input equal. No claim of faster SQL reads.

## Concurrency and failure boundaries

[Four readers and two identical submissions](../review/race.py) produced 253 old
and 94 new observations. No mixed watermark, 15-minute count, 60-minute count,
merchant volume or stale flag occurred. One write applied and the other reported
an idempotent retry. All 112 historical quotes still matched. Separately,
[the transaction probe](../warehouse/serve_history.py) held a write open. The
restricted reader saw the previous state and a competing writer timed out on the
row lock. Forced rollback left the original state intact.

Run `python run.py verify` in a disposable checkout. Then `python review/load.py`
writes local measurements to `.work/serving/load.json`. Run
`python review/race.py --apply-demo` last. It permanently appends the two
demonstration events to this checkout's local feed and writes
`.work/serving/concurrent.json`. To measure the old service, use a separate
full checkout of efd643d with the two original benchmark scripts from 9a03563
(`review/load.py` and `warehouse/append_cost.py`) and the same procedure through
the load command. Timing varies. No submitted data is rewritten.

PostgreSQL [full refresh behavior](https://www.postgresql.org/docs/17/sql-refreshmaterializedview.html),
[snapshot isolation](https://www.postgresql.org/docs/17/transaction-iso.html) and
[row locking](https://www.postgresql.org/docs/17/explicit-locking.html) explain
the database design. The service uses [explicit psycopg transactions](https://www.psycopg.org/psycopg3/docs/basic/transactions.html)
to release snapshots before handing a connection to another request.
