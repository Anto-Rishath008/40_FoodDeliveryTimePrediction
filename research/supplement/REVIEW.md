# Team 40 · Track B | Independent review of delivery-time predictions

**Keep release 6c6f8fa for competition scoring. Present 410d5e7 as supplementary research.**
The candidate improved accuracy consistently in synthetic replay. Its longer history requirements,
slower single-order path and sensitivity to unusual inputs prevent a production recommendation.

## What the evidence establishes

All numbers below are **secondary experiments**. No official evaluation data, scores, model weights
or predictions were opened for this comparison. We regenerated the three previously scored synthetic
populations and refitted both frozen recipes. This verifies reproducibility and adds no new test data.

| Future orders | Count | Release recipe MAE, min | Robust spline MAE, min | Reduction |
|---|---:|---:|---:|---:|
| All | 408,000 | 8.6117 | 8.2846 | 3.80% |
| Ordinary | 264,104 | 7.5103 | 7.4151 | 1.27% |
| Festival | 143,896 | 10.6332 | 9.8804 | 7.08% |

[Independent replay](verification.json) matched all nine input and all three paired prediction file
hashes exactly. The saving was 19.6 seconds per order, or 5.7 seconds on ordinary orders. Omitting
any one replication left savings between 0.251 and 0.409 minutes. All 12 weeks improved.

- **Integrity.** The [protocol](../PROTOCOL.md) fixed the three hash-derived seeds before fitting.
  Selection preceded generation. A separate [prediction commit](../predictions.lock.json) preceded
  scoring. We confirmed the Git sequence, the unchanged parent simulator and all three seeds.
  Local process separation and file hashes support this account. Git cannot prove absence of private
  experiments or earlier access.
- **Temporal and comparator checks.** Each world used 112 days of history and the next 28 days of
  quotes. Both models excluded the same 22, 21 or 41 pending training labels. The comparator used
  the production feature order, model settings and fit seed. Both received the same rows and
  prediction floor. The spline used richer historical inputs. This tests the combined feature and
  model change. The analysis cannot attribute the gain solely to the model family.
- **Selection.** The [development audit](development_check.json) recovered all 50 cached prediction
  files and their MAEs on 251,496 validation rows. Excluding the 24 labels still pending at the SQL
  cutoff changed the saving from 0.091233 to 0.091226 minutes. The equal blend led the
  spline by 0.00088 minutes. The predefined time tie-break selected the spline. Timing is sensitive
  to hardware. The discretionary screen and stopping order lack a timestamped trial registry.
- **Uncertainty.** The reproduced paired weekly bootstrap interval for the saving was 0.100–0.551
  minutes. It conditions on three worlds with four weeks each and resamples the festival mix. The
  three world-level wins alone give a one-sided sign-test probability of 0.125 under independent
  fair signs. Festival rows accounted for 35.3% of orders and 81.2% of the total gain. Shared
  simulation rules, quarter-hour alignment and common reporting conventions limit transfer claims.

## Engineering evidence

Measurements used Windows, an i9-13980HX, eight numerical threads, Python 3.12.2 and PostgreSQL 17.5.

| Measured path | Release | Candidate |
|---|---:|---:|
| Median CPU fit, roughly 500k rows | 6.26 s | 5.44 s |
| Median 136k-row prediction with prepared features | 306 ms | 58 ms |
| Matched single-order median / p95 | 20.4 / 33.6 ms | 59.5 / 80.2 ms |
| SQL portion of single-order median | 0.94 ms | 1.86 ms |

The [154 matched requests](online.json) include ties, missing values and time boundaries. Timings
include request validation, warm local SQL, Python feature construction and prediction. They exclude
HTTP, connection startup, watermark retrieval, refresh contention and concurrency. The audit adapter
uses DataFrames per request. These numbers describe this prototype. The earlier 0.046 ms measured
only a prepared-vector prediction. Pair replay peaked at 4.21 GiB working set. Additional batch
features took a median 2.08 s across 636k quotes. The full candidate batch path therefore cost more
than its final prediction step suggests.

The [PostgreSQL reconstruction](parity_check.json) compared all 196 columns on 136,000 orders in
replication 1, including 14,938 rows sharing timestamps. Maximum feature difference was 2.39e-7,
maximum prediction difference 8.48e-9 minutes. SQL computes history independently. Both paths reuse
the final Python spline algebra. The auxiliary indexed state consumed 133.55 MiB and took 14.47 s
to build and analyze. The full lateral lookup export took 32.31 s. An initial audit adapter mixed
UTC and local minutes. The corrected adapter passed a fresh end-to-end SQL replay.

**Release blockers.** The live feed lacks historical weather and active orders. The research
window code truncates subsecond timestamps and assumes day indices below 200. An accepted extreme
input (100 km, 240-minute prep, cycle, ten active orders, storm, gridlock, rating 1) gave 816.2
minutes vs 120.2. Neither value is ground truth. The divergence shows extrapolation risk. The
adapter rejected stale, fractional-second, invalid-distance and target-bearing requests. Cold
merchant and missing rider inputs returned a finite estimate. These guards are experimental.

**Stop further tuning for this competition.** Doubling recent history from 42 to 84 days saved
only 0.0011 minutes on the screening fold. Two final refinements missed the gain threshold. The
remaining error floor is unknown. New queue, dispatch or route observations and an independent
operating environment would give a stronger next test than reusing these outcomes.

## Reproduction

Run from the extracted folder. Python 3.12 with the standard library suffices for the first command.
For the remaining steps install the pinned requirements in an isolated environment. The last two
scripts require PostgreSQL 17 binaries on PATH or PGBIN and run private temporary local clusters.
No existing database credentials, GPU or Git history are needed for these commands.

```powershell
python research/supplement/verify.py
python -m pip install -r requirements.txt
python -m pytest -q research/test_research.py
python research/supplement/recheck.py
python research/supplement/parity.py
python research/supplement/online.py
```

Outputs go to .work/independent. Replay compares MAEs within 1e-8 minutes and reports exact hash
matches separately because numerical libraries can change the last digits. The optional original
development cache audit and Git history checks require the author checkout. See
[the integration map](INTEGRATION.md) and [original research report](../REPORT.md).
