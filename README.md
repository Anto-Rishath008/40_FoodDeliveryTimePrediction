# Team 40 · Food Delivery Time Prediction

**Individual submission** · Anto Rishath A · CB.SC.U4AIE23103 · Team size 1

GitHub account `Anto-Rishath008` · Submission name `40_FoodDeliveryTimePrediction`

Track B · **8.589 minutes sealed MAE** on 136,000 synthetic orders. The training median scored 16.517 and ridge scored 9.506. The selected model reduced error by **48.0% against median** and **9.65% against ridge**. Its biggest weakness is underestimating festival delays.

| Held-out period | Orders | Median MAE | Ridge MAE | Model MAE | Under by >10 min |
|---|---:|---:|---:|---:|---:|
| Ordinary | 87,966 | 13.174 | 7.761 | 7.311 | 13.98% |
| Festival | 48,034 | 22.638 | 12.701 | 10.929 | 24.64% |
| All | 136,000 | 16.517 | 9.506 | **8.589** | 17.74% |

[Predictions](predictions.csv) · [Evaluation and error analysis](docs/evaluation.md) · [Operations brief](docs/operations.md) · [Requirements](docs/coverage.md)

**Serving result.** With eight local clients, p95 fell from **639 to 105 ms** and throughput rose from **17.69 to 106.39 requests/s**. The [benchmark](docs/serving.md) includes a failed intermediate version, concurrent writes and exact feature checks.

**From test to service.** The [live SQL checks](review/incremental.json) matched all six history features on **136,000/136,000 orders**. The [HTTP sample](review/parity.py) matched **112/112** submitted estimates at six decimals. Run `python run.py` for the [local reviewer](http://127.0.0.1:8040/), or `python run.py verify` to repeat both checks.

**Check the score first.** In a full Git clone with Python 3.10+ and Docker Compose v2 (Linux containers), run `python run.py judge`. This regenerates the sealed data and scores the committed CSV without training or PostgreSQL. For a Git-only provenance check with Python, run `python run.py audit`.

![Daily MAE in minutes, April 28 to May 25. All three lines peak on May 18. The model stays below both baselines.](docs/daily.png)

The model beat both baselines on **28 of 28 dates**. Even so, on May 18 it underestimated by 10.90 minutes on average. The shaded week accounts for 35.3% of orders and 49.1% of misses over ten minutes. A single simulated event cannot establish how the next one will behave.

## Run from a full clone

For the interactive app, run this from the checkout root. The initial build downloads the runtime and packages. No host database, Python packages or keys required.

```sh
python run.py
```

Open the [local reviewer](http://127.0.0.1:8040/). Try **Festival evening**. The model returns 56.01 minutes. Scroll to **What changes this estimate?** and compare one fewer active order (−4.79 minutes) with a five-minute reduction in quoted prep (−5.82). These differences describe the model's response. Actual savings would require an intervention study. **Evaluation** shows daily errors and signed bias from the committed report. [OpenAPI](http://127.0.0.1:8040/docs) · [Running version](http://127.0.0.1:8040/version)

Setup builds the image, runs tests, verifies the split, loads PostgreSQL, installs migrations, refits the fixed configuration, checks the model digest, publishes quote history and probes the API. Repeating setup resets this checkout's disposable database and any locally appended arrivals.

| Review task | One command |
|---|---|
| Run the automated tests | `python run.py test` |
| Generate and split data, load PostgreSQL, run index and partition scripts, reproduce the bundle, both scores and live checks | `python run.py verify` |
| Also repeat chronological model selection and confirmation | `python run.py research` |
| Stop the local services | `python run.py stop` |

Results go into ignored .work directories. The committed prediction file stays unchanged. See [deployment and troubleshooting](docs/runbook.md) and [configuration](.env.example).

## Why this model?

At order acceptance, estimate minutes to the recipient using only contemporaneous readings and earlier arrivals. Recent zone demand approximates queue pressure. A merchant's previous quotes provide context when prep is missing. Zone is an explicit categorical predictor. Merchant ID groups past quotes and order ID aligns results. Neither ID enters directly. The model never sees the generator's latent state, future orders or prior test outcomes.

| Development cohort | Median | Ridge | LightGBM L1 | Selected histogram boosting L1 |
|---|---:|---:|---:|---:|
| Three expanding validations | 13.243 | 7.858 | 7.465 | 7.465 |
| Reserved confirmation | 13.031 | 7.746 | — | 7.341 |

The near tie went to histogram boosting on unrounded MAE. Tuning gained less than our predefined 0.01-minute threshold, so we kept 160 iterations and 31 leaves. Adding history reduced validation error by about 0.23 minute. The strongest confirmation signals were distance, quoted prep and zone history. [Model comparisons](estimator/choice.json) and [the decision rule](docs/selection.md) show the rejected alternatives.

## Supplementary research

Two separate studies tested different synthetic populations. Both are offline. Neither changed the official forecast.

- [Earlier paired trial](docs/research/README.md) · Across 408,000 orders, a robust spline scored 8.2846 minutes versus 8.6117 for the refitted histogram. It required extra history, took longer per request and extrapolated poorly. Check the records with `python research/verify.py`.
- [Reliability trial](reliability/README.md) · On **another** 408,000 orders, a residual correction saved 0.255 seconds over the spline, below our minimum. An 80% interval covered 79.86% overall but only 76.52% under high demand. Risk estimates failed subgroup checks. No individual probabilities or intervals are served. Check the records with `python reliability/check.py`.

## What keeps the test independent?

1. Commit `9f4adf9` registered the [seed and split](protocol.json), [fingerprints](seal.json) and [protocol](docs/protocol.md) before any fitting. All 500,000 development orders precede the last 28 days.
2. Each fold uses only completed training outcomes. An offline non-root container sees a read-only development export. Selection was locked in `d48944a` before confirmation.
3. Commit `02b43b0` froze the [bundle digest](evidence/refit.json) and [evaluation code hashes](evidence/freeze.json). Holdout inference used only quote snapshots and earlier observable arrivals.
4. Commit `3c247ce` recorded every prediction and [comparator hash](evidence/receipt.json) before outcomes were joined. See the [full score](evidence/score.json) and [independent verification](evidence/judge.json).

## PostgreSQL and live serving

One wide, typed [order snapshot](warehouse/schema.sql) preserves the quote as it was observed, avoiding joins to mutable profiles. PostgreSQL supports transactional bulk loads, [explicit time windows](warehouse/windows.sql) and consistent live reads. Zone or merchant equality followed by a time range fits two composite B-trees. Warm medians on 500,000 rows fell from 17.474 to 0.061 ms for the zone lookup and 15.895 to 0.033 ms for merchant history. The planner replaced parallel sequential scans with bitmap index scans. These are database execution times for one fixed case. [Plans and buffers](evidence/plans.json) · [Storage, partitioning and monitoring](docs/database.md).

The [festival benchmark](evidence/partitions.json) compares identical flat and monthly quote histories. PostgreSQL read only May, reducing median query time from 62.836 to 25.425 ms. The [service image](Dockerfile) runs under [Compose](compose.yaml). [GitHub Actions](.github/workflows/check.yml) runs Ruff, tests and the independent judge on pushes.

**Data-layer change.** The [zone pressure query](warehouse/pressure.sql) compares the last 15 minutes with the previous 45, including traffic coverage, gridlock and missing prep counts. It reuses the zone index without changing the order schema. [Before and after plans](evidence/pressure.json) show matching results on 500,000 rows. This is the chosen adaptation to the general kickoff requirement. No more specific instruction has been confirmed.

### What changed after scoring?

The original API used development history alone. The submitted predictions already included earlier arrivals during the holdout. The service combines a [materialized development snapshot and incremental feed](warehouse/serving.sql) with strictly earlier lookups. [Local updates](docs/runbook.md) advance the watermark and insert events atomically. The frozen model, evaluation, CSV and receipts are unchanged.

**Try a failure case.** Set distance to 100 km. The API accepts the value, but the longest trip in the fitted development rows was 28.74 km. The reviewer now flags this extrapolation risk. It checks [ten numeric inputs](review/support.json) without modifying the estimate.

| Serving agreement | At 7d10856 | Updated |
|---|---:|---:|
| Orders with all six SQL inputs equal to replay | 27 / 136,000 | 136,000 / 136,000 |
| HTTP estimates equal to CSV at six decimals | 5 / 112 | 112 / 112 |

[Measurement plan](review/protocol.md) · [SQL results and plans](review/incremental.json) · [HTTP sample](review/parity.py). These checks measure implementation fidelity. They add no new accuracy result.

## Scope and ownership

This synthetic completed-order benchmark has no cancellation labels or real-world calibration. The local API warns when history is incomplete. The CSV uses `order_id,predicted_delivery_minutes` pending confirmation of the official template. No public deployment or reviewer access is implied.

**Anto Rishath A** is Team 40's sole participant under the coordinator's individual-participation update. Work under this account covers data generation and splitting, PostgreSQL schema and queries, model selection and evaluation, API and reviewer interface, testing, CI and documentation. OpenAI Codex assisted throughout. See [AI usage and corrections](AI_USAGE.md) and the [five-page requirement audit](docs/coverage.md).

[Data and assumptions](DATA.md) · [Architecture](docs/architecture.md) · [API reference](docs/api.md) · [Runbook](docs/runbook.md) · [Limitations](docs/limitations.md)
