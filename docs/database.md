# Data model and measured query plans

PostgreSQL provides typed COPY, transactional migrations, timestamp RANGE windows and a real query planner on one local service. The same engine can answer point lookups and run the offline windows. Another store would add synchronization and expiry decisions without evidence of a latency bottleneck.

## Immutable order snapshots

[Schema](../warehouse/schema.sql) · [Load and checks](../warehouse/manage.py) · [Indexes](../warehouse/indexes.sql) · [Reader privileges](../warehouse/reader.sql)

The primary key rejects duplicate orders. Timestamptz preserves the instant. Distance, rating, prep quote and recorded minutes use fixed precision. Domains, bounds and assignment coherence are enforced at load. Nullable snapshot values encode an observed absence. Missing prep never becomes zero. Outcomes are available to development training only after the implied completion. The API role can read five development columns, five columns from the serving view and the serving clock. It can execute the pressure function. It has no grant to modify application tables or read outcomes.

A wide row keeps the historical quote intact when a merchant's estimate or rider's rating later changes. Separate mutable profiles would require effective-time joins. Repeating a small number of category strings costs space but removes those joins. Merchant is a grouping key. No customer, rider identity, profile or route table is needed. The primary key provides integrity. No timing gain is claimed for it.

## Offline and online parity

The [window query](../warehouse/windows.sql) counts prior arrivals in 15 and 60 minutes, measures the preceding hour's mean observed prep and heavy-or-gridlock share, and counts prior merchant volume and averages its quotes over seven days. Missing readings are skipped by averages. Counts include arrivals even when the quote is missing. Empty history gives zero counts and null means. All frames include their left endpoint and end one microsecond before acceptance, excluding all peers at that instant. A row offset could expose a tied quote.

[Zone](../warehouse/live_zone.sql) and [merchant](../warehouse/live_merchant.sql) lookups use bound times and identical half-open intervals in one repeatable-read snapshot. The [SQL regression fixture](../warehouse/checks.py) checks peers, a one-microsecond difference, late changes, left edges, cold start and equivalence to both live statements. Batch replay uses seven days of prior development context and test snapshots without outcomes. It filters to output keys after computing windows.

### Freshness and consistency

A direct query of the development table sees its committed changes immediately but misses all later arrivals stored separately. The materialized base is a snapshot. It stays current only because that history is immutable between builds. Any change to the base history would require republication. The incremental feed exposes new orders when the writer commits, without a TTL. A request already in flight keeps its earlier snapshot. The operator sets the completeness boundary. Missing events, stale source readings or late corrections can still invalidate that assertion. There is no claim of instantaneous ingestion.

### Serving after the development cutoff

The development table is immutable between setups. The [publication job](../warehouse/serve_history.py) loads 136,000 digest-checked, outcome-free snapshots separately and builds [serving.orders](../warehouse/serving.sql) over both sources. At each request the exact lookups above read only times strictly before acceptance. The reader sees five columns through the union view and a singleton clock. The 500,000-row materialized base isolates the service from the wider training table. The append-only feed starts with 136,000 rows. No raw feed grant, outcome grant or API write path is needed. The earlier monitoring function remains a development-only example.

With development alone, 135,973 later orders differed from the hashed replay on at least one of six inputs. With the union view, **zero differed**. Both runs applied the actual statements as lateral queries with null-safe tuple comparison. The [plans](../review/incremental.json) cover 636,000 rows, the first May 12 quote after 20:00 IST and seven warm repetitions. The planner switched from sequential scans to a base index scan and a bitmap index scan on the feed. Zone median fell from 19.750 to 0.041 ms and merchant from 16.092 to 0.031 ms. Both branches have composite B-trees on (zone, accepted_at) and (merchant_id, accepted_at). All four appear in the plans and together cost about 38.3 MiB.

The earlier full refresh rebuilt both indexes for every batch. Now [local writers](../warehouse/ingest.py) lock only the singleton clock row with FOR UPDATE, reject overlaps, append to the feed and advance the exclusive watermark in one transaction. A development-key check and the feed primary key keep the two sources disjoint, so UNION ALL avoids deduplication. The API takes one repeatable-read snapshot of the clock and both lookups. While a writer is active the reader can still see the previous committed state. Completeness depends on the operator's watermark. The cost is a second index probe on each lookup, duplicate storage of the five development columns and maintenance of the two feed indexes. See [latency, consistency and rollback evidence](serving.md).

## Before and after on 500,000 rows

Run `python run.py verify` from a full clone or `python run.py bench` on an existing setup. [Measurement script](../warehouse/bench.py) and [complete plans](../evidence/plans.json) include parameters, node times, buffer counts and settings. PostgreSQL 17.12 picked its own plans after ANALYZE. The primary key stayed in place. We used the first order at or after 20:00 IST on April 26, zone 6 and merchant 656. Results matched exactly. After an initial result read we sorted seven EXPLAIN ANALYZE runs per case and retained each median plan.

| Query | Before, ms | After, ms | Shared hits | Plan change |
|---|---:|---:|---:|---|
| One hour in a zone | 17.474 | 0.061 | 6,488 → 11 | Parallel sequential scan to bitmap scan on (zone, accepted_at) |
| Seven days for a merchant | 15.895 | 0.033 | 6,488 → 34 | Parallel sequential scan to bitmap scan on (merchant_id, accepted_at) |

The two B-trees took 0.379 seconds together to build on this machine and used about 30.1 MiB combined. Equality on the leading key narrows the timestamp range. Both indexes add maintenance on insert. These are warm single-parameter SQL execution times, excluding network, model inference and planning. They say little about full analytical scans, concurrent loads or cold storage.

## Adapting the data layer

The [additive migration](../warehouse/pressure.sql) gives dispatch a query for recent demand, coverage and missing prep. It returns the latest 15-minute and preceding 45-minute counts, reported traffic count, gridlock reports and missing prep count over the hour. Compare latest volume with prior volume divided by three. Divide gridlock reports by observed traffic, leaving the share unknown when coverage is zero. No new columns, backfill or index were needed. This implements a new query pattern under the page 2 requirement. No specific additional field or prescribed query has been confirmed.

`python run.py monitor` checks the function as the reader and temporarily removes only the zone index within a rolled-back savepoint for the comparison. The [plans](../evidence/pressure.json) on the same 500,000 rows show a merchant-index scan at 7.385 ms without the zone index and a zone bitmap scan at 0.054 ms with it. Results were identical. Run these maintenance benchmarks away from active traffic because DDL takes locks.

## Partition design

Keep the serving table simple at this scale. For a longer history, range-partition by acceptance time on monthly IST boundaries. Precreate the next month, route late rows by their event time, and detach old months for archival after the training retention window. Date-limited validation can skip unrelated months. Rolling calculations must still include the preceding seven days across a boundary. Dropping the previous month prematurely would bias cold starts.

A partitioned primary key must include the partitioning column. Use (accepted_at, order_id) plus an ingestion deduplication registry when global key uniqueness is required. Smaller local indexes can help time-bounded reads. Monthly maintenance, late arrivals, additional planning and queries across many months add cost. No physical speedup is assumed for the serving table.

### Festival pruning experiment

After scoring, [a scratch benchmark](../warehouse/partition_bench.py) copied the same 636,000 quote snapshots without targets into flat and [monthly tables](../warehouse/partitions.sql). Both had the same two composite index definitions. Neither replaces the permanent development table. The [festival query](../warehouse/festival.sql) grouped May 12–18 IST by zone and returned identical counts for orders, traffic readings, gridlock and missing prep. Both totals covered the 48,034 festival orders.

The [plans](../evidence/partitions.json) show a sequential scan of the whole flat relation versus a scan of hist_may alone. January through April were pruned. Median execution time across seven repetitions fell from 62.836 to 25.425 ms, with 7,704 versus 1,491 local blocks read. The measured setup included table creation, copy into partitions, index builds and analysis. This temporary-table experiment tests analytical pruning, not concurrent serving performance. Reproduce with `python run.py partitions` after launch or as part of verify.
