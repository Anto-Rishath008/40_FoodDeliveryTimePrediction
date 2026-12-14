# Delivery population

All 636,000 rows are original synthetic completions. There are no third-party records, personal details, business datasets or scraped coordinates. The generator is the source. No external dataset licence is needed. Reproduce with `python run.py generate` after building the image or use the full launch command in README.

## How to read one row

| Field | Measurement at acceptance or outcome |
|---|---|
| order_id | Unique, shuffled join key. Never a predictor |
| accepted_at | Quote instant in UTC, second resolution. Local hour and weekday are computed in Asia/Kolkata |
| zone, merchant_id | Fictional service area 0–11 and store. Only zone enters directly. Store identifies historical peers |
| distance_km | Estimated restaurant-to-recipient distance, km to two decimals |
| prep_minutes | Kitchen's quote in minutes, potentially missing. Actual preparation is latent |
| weather, traffic | Local dry/rain/storm and light/steady/heavy/gridlock snapshots. Either can be missing. Traffic may lag by one 15-minute cell |
| rating | Provisional courier rating 1–5. May be missing even with assignment |
| active_orders, vehicle | Existing workload before this job and cycle, motorbike or car. Both unknown when the assignment snapshot is absent |
| delivery_minutes | Minutes from acceptance to recipient, recorded to hundredths. Only a training outcome once its implied completion has elapsed |

## Assumptions and their limits

The two periods have fixed order totals. Within each period arrivals follow nonuniform exposure over 15-minute cells in 12 zones. Local demand varies with size, recurring meal peaks, weekends, persistent surges and correlated weather. A geometrically decaying queue accumulates earlier arrivals relative to capacity. The festival concentrates orders later in the day and changes road conditions in central zones. There is no fixed festival penalty in the outcome. Work and traffic persist across the cutoff.

Merchants have different typical prep times. Couriers differ in observed vehicle, noisy ratings and hidden skill. Both pools grow. An order waits for both the courier and kitchen. A late courier can therefore mask fast preparation. Handoff friction, variable travel pace, existing jobs, building access and occasional disruptions add uncertainty. Stale and missing snapshots become more common under load. Realized components and simulation state are unavailable at quote time and never enter feature code. The formulas and constants in [generate.py](synth/generate.py) are illustrative assumptions. We did not calibrate them to a real fleet.

This is a completed-order sample. Cancellations and exact routes are absent. Couriers are sampled from a pool, not tracked as mutually exclusive assignments on a street network. Active counts simulate snapshots. The demand process is conditional on period totals. Latent congestion and delivery outcomes are correlated within time and place. One simulated festival cannot represent the diversity of real operational changes.

## Fixed split

The independent [audit](synth/audit.py) checks all keys, ordering, membership hashes and target redaction. [The seal](seal.json) records canonical LF CSV digests with empty nulls, explicit UTC times and fixed decimal output. The seed is 20261215. Membership digests use chronological little-endian int64 keys with ties ordered by key. The [protocol](docs/protocol.md) and generator precede all fits in history.

| IST interval, inclusive dates | Decisions | Orders |
|---|---|---:|
| Jan 6 – Apr 27, 2025 | Development, including the reserved last fortnight | 500,000 |
| Apr 28 – May 11 and May 19 – 25 | Ordinary holdout | 87,966 |
| May 12 – 18 | Shifted holdout | 48,034 |

The holdout is 21.38% of orders. Windows use whole days and share no keys. Missing observations survive cleaning. Invalid types, bounds, duplicates or inconsistent assignment fields abort the transaction. Pending labels are masked at export and again by fold completion time. They still contribute observable snapshots. This censors some slow deliveries at validation boundaries. All held-out completions are scored.

[Development checks](evidence/inspect.json) use only the first 98 days. Median observed duration was 45.20 minutes and the 99th percentile 102.80. Prep was missing on 20,125 quotes. The missing fraction rose from 3.9% with zero recorded active orders to 6.9% with four. A rounded distance and prep pair still left substantial variation in outcomes. Neither field measures a realized duration.
