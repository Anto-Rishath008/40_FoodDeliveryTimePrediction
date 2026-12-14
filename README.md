# Team 40 · Food Delivery Time Prediction

Track B · **8.589 minutes sealed MAE** on 136,000 synthetic orders. The training median scored 16.517 and ridge scored 9.506. The selected model reduced error by **48.0% against median** and **9.65% against ridge**. Its biggest weakness is underestimating festival delays.

| Held-out period | Orders | Median MAE | Ridge MAE | Model MAE | Under by >10 min |
|---|---:|---:|---:|---:|---:|
| Ordinary | 87,966 | 13.174 | 7.761 | 7.311 | 13.98% |
| Festival | 48,034 | 22.638 | 12.701 | 10.929 | 24.64% |
| All | 136,000 | 16.517 | 9.506 | **8.589** | 17.74% |

[Predictions](predictions.csv) · [Evaluation and error analysis](docs/evaluation.md) · [Operations brief](docs/operations.md) · [Requirements](docs/coverage.md)

## Run from a full clone

Use Python 3.10+, Git and Docker with Linux containers and the Compose v2 plugin. No host database, package installation or keys required. Run from the checkout root. The initial build downloads the pinned runtime and packages.

```sh
python run.py
```

This builds the image, runs the tests, generates and verifies the split, loads PostgreSQL, installs migrations, refits the fixed configuration and checks the model digest. It starts the service on [localhost:8040](http://127.0.0.1:8040/docs) and probes the real API. The database is disposable and private to this checkout. A repeated full setup replaces its orders table.

| Review task | One command |
|---|---|
| Score the committed CSV from scratch without refitting | `python run.py judge` |
| Run the automated tests | `python run.py test` |
| Reproduce the bundle, forecasts, benchmarks, both scores and live probes | `python run.py verify` |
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

## What keeps the test independent?

1. Commit `9f4adf9` registered the [seed and split](protocol.json), [fingerprints](seal.json) and [protocol](docs/protocol.md) before any fitting. All 500,000 development orders precede the last 28 days.
2. Each fold uses only completed training outcomes. An offline non-root container sees a read-only development export. Selection was locked in `d48944a` before confirmation.
3. Commit `02b43b0` froze the [bundle digest](evidence/refit.json) and [evaluation code hashes](evidence/freeze.json). Holdout inference used only quote snapshots and earlier observable arrivals.
4. Commit `3c247ce` recorded every prediction and [comparator hash](evidence/receipt.json) before outcomes were joined. See the [full score](evidence/score.json) and [independent verification](evidence/judge.json).

## PostgreSQL and live serving

One wide, typed [order snapshot](warehouse/schema.sql) preserves the quote as it was observed, avoiding joins to mutable profiles. PostgreSQL supports transactional bulk loads, [explicit time windows](warehouse/windows.sql) and consistent live reads. Zone or merchant equality followed by a time range fits two composite B-trees. Warm medians on 500,000 rows fell from 17.474 to 0.061 ms for the zone lookup and 15.895 to 0.033 ms for merchant history. The planner replaced parallel sequential scans with bitmap index scans. These are database execution times for one fixed case. [Plans and buffers](evidence/plans.json) · [Storage, partitioning and monitoring](docs/database.md).

The additional [festival benchmark](evidence/partitions.json) compares identical flat and monthly quote histories. PostgreSQL read only the May partition, reducing median query time from 62.836 to 25.425 ms. The API has its own Docker build target. GitHub Actions runs Ruff and the test suite on pushes.

## Scope and ownership

This is a synthetic completed-order benchmark. It has no cancellation labels or real-world calibration. The API serves a fixed development snapshot and warns about stale inputs. The CSV uses `order_id,predicted_delivery_minutes` pending confirmation of the official template. There is no public deployment.

**Anto-Rishath008** is the sole Git author recorded so far, responsible for the synthetic data, modeling, PostgreSQL, service, verification and documentation with Codex assistance. No contributions are attributed to other members without their own evidence. See [AI usage and corrections](AI_USAGE.md).

[Data and assumptions](DATA.md) · [Architecture](docs/architecture.md) · [API reference](docs/api.md) · [Runbook](docs/runbook.md) · [Limitations](docs/limitations.md)
