# Supplementary research · Team 40

**The official sealed MAE is 8.589 minutes.** The [submitted predictions](../../predictions.csv)
and [official judge report](../../evidence/judge.json) belong to the frozen histogram boosting model
at `6c6f8fa`. That model remains in service. The supplementary experiments used separate synthetic
orders and did not inform the official predictions.

| Evaluation | Orders | Production recipe MAE | Robust spline MAE |
|---|---:|---:|---:|
| Official sealed submission | 136,000 | **8.589** | Never scored |
| Independent synthetic comparison | 408,000 | **8.6117** | **8.2846** |
| ↳ Ordinary periods | 264,104 | 7.5103 | 7.4151 |
| ↳ Festival periods | 143,896 | 10.6332 | 9.8804 |

Compare only the two models on the same orders. Refitting the production recipe on each new
history explains why its secondary score differs from its official score. The paired reduction was
**0.3271 minutes per order (19.6 seconds, 3.80%)**. On ordinary orders the saving was 5.7 seconds.

## What changed and why we kept the release

The challenger fits a robust piecewise linear model with 196 inputs. It relates recent demand
to a zone's usual share of orders and lets workload and travel conditions change the effect of
distance. The [development comparison](../../research/development.json) used four expanding
windows and 251,496 future quotes. The spline scored 7.3436 against 7.4349 for the production
recipe. A blend scored 7.3428. Within the preset 0.002-minute margin, faster batch prediction
decided the tie. Only the selected pair went forward.

| Measured path | Production recipe | Spline |
|---|---:|---:|
| Median prediction time, 136,000 prepared rows | 306 ms | 58 ms |
| Median single order including SQL and features | 20.4 ms | 59.5 ms |
| 95th percentile single order | 33.6 ms | 80.2 ms |

- **Serving cost.** The extra features took a median 2.08 seconds to build over 636,000 quotes.
  [154 paired requests](../../research/supplement/online.json) used a warm local database and included
  validation, history lookup, feature construction and prediction. They excluded HTTP, new connections
  and concurrent refreshes.
- **Missing history.** The current feed lacks historical weather and active rider orders. A separate
  [PostgreSQL prototype](../../research/supplement/parity_check.json) matched the batch features
  within 0.00001 on all 136,000 orders in one replication. Its extra state used 133.55 MiB.
- **Extrapolation.** An API-valid stress case with a 100 km trip, 240 minutes of prep and ten active
  orders yielded 816 minutes from the spline and 120 from production. Neither is a measured outcome.
  The research code also truncates fractional seconds and assumes a history under 200 days.

## How independent was the comparison?

All original development days had already been used. The [research protocol](../../research/PROTOCOL.md)
at `4654df6` fixed the acceptance rule and a hash-based schedule of three new seeds. The recipe
froze at `8fdcfab` before generating the populations. Each used the unchanged simulator, 500,000
historical orders over 112 days and the next 28 days for evaluation. Both fits excluded unfinished
training orders. History excluded the current timestamp and all ties. The
[prediction hashes](../../research/predictions.lock.json) at `8d6aca7` preceded the
[secondary score](../../research/secondary_results.json) at `9564e5a`.

The [audit replay](../../research/supplement/verification.json) matched all three paired prediction
files byte for byte. The spline improved all 12 weeks. The paired 95% interval for the saving was
0.100–0.551 minutes using 10,000 draws of whole weeks within replications. Festival orders accounted
for 35.3% of rows and 81.2% of the gain. All three replications share one simulator and just three
festival weeks. The interval is conditional on those populations. Transfer to actual deliveries
remains untested. The replay checked existing evidence and supplied no extra independent trials.

## Reproduce from a full clone

Run from the repository root. The first command checks production provenance. The second checks
the supplementary history, seed schedule, selection, weighted scores and recorded parity using
Python 3.10+ and Git. Neither command fits a model.

```sh
python run.py audit
python research/verify.py
```

For an optional full secondary replay, use Python 3.12 in a separate environment and the existing
[pinned requirements](../../requirements.txt). This command regenerates only the three secondary
populations, refits the two recipes and checks the saved statistics. It writes under ignored
`.work/independent/`. The paired replay used about 4.21 GiB of peak working memory. Timing and last
digits can vary by platform. The [script](../../research/supplement/recheck.py) checks MAE within
0.00000001 minutes and reports exact prediction hash agreement separately.

```sh
python -m pip install -r requirements.txt
python research/supplement/recheck.py
```

The production launcher, including `python run.py research`, remains separate. No extra package,
database or GPU is required for the recorded checks. The original
[experiment code at 410d5e7](https://github.com/Anto-Rishath008/40_FoodDeliveryTimePrediction/tree/410d5e73bc470fb681f17722eca9e24eac2d6f91/research)
and [SQL and serving audit at 652b82c](https://github.com/Anto-Rishath008/40_FoodDeliveryTimePrediction/tree/652b82c276d4e516fe4b02ce57e506a5bb8f7062/research/supplement)
remain in this repository's history. The original protocol's local-only scope applied during
research. This appendix publishes the authorized evidence in the private submission repository.
