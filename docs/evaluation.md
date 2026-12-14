# How much did the estimate improve?

**The model saved 7.93 minutes of absolute error per order against the median baseline, and 0.92 against ridge.** It underestimated the hardest festival orders. These are paired differences on one simulated population. They do not predict a real fleet's accuracy.

## What was decided before testing

[Seal 9f4adf9](../seal.json) precedes regression and even constant fitting. The three expanding training sets have 56, 70 and 84 days of order history. Each validation window covers the next 14 full local days. The final development comparison covers days 99–112. Labels must have arrived strictly before a decision, including at the end of validation. Orders completing at the boundary are pending.

| Origin in days | Train | Pending | Validate | Pending | Median | Mean | Ridge | Selected |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 56 | 248,480 | 24 | 64,771 | 36 | 13.351 | 13.512 | 7.888 | 7.495 |
| 70 | 313,275 | 36 | 63,324 | 37 | 13.221 | 13.385 | 7.834 | 7.448 |
| 84 | 376,635 | 37 | 62,717 | 17 | 13.153 | 13.352 | 7.851 | 7.450 |
| Pooled selection | | | 190,812 | 90 | 13.243 | 13.417 | 7.858 | 7.465 |
| 98, confirmation only | 439,389 | 17 | 60,570 | 24 | 13.031 | 13.279 | 7.746 | 7.341 |

All error figures are MAE in minutes, the sum of absolute errors divided by eligible orders. The training median minimizes constant MAE. The mean exposes sensitivity to the skewed tail. [Ridge](../estimator/train.py) uses all required observations. Each fold learns medians, missing indicators, scaling and one-hot categories only from its training rows. Zone enters as a category. Merchant and order IDs and realized outcomes never enter as direct predictors. Tree inputs use fixed categorical domains, native missing numerics and no random early stopping. Absolute loss targets the conditional median and accommodates noisy long trips.

## Which changes mattered?

| Experiment | Steps | Leaves | Minimum leaf size | Learning rate | Pooled MAE |
|---|---:|---:|---:|---:|---:|
| LightGBM L1 | 160 | 31 | 80 | .085 | 7.4652 |
| Histogram boosting L1, selected | 160 | 31 | 80 | .085 | 7.4645 |
| Shallower | 300 | 15 | 120 | .075 | 7.4608 |
| More regularization | 260 | 31 | 140 | .065 | 7.4573 |
| More leaves | 195 | 55 | 100 | .075 | 7.4632 |

The initial family difference was less than a second. The best tuned gain was 0.0072 minute, below the precommitted [0.01 threshold](selection.md). Only the slightly better family was tuned. With the retained configuration the model using quote fields scored 7.692. Explicit peak and weekend flags brought that to 7.690. Adding zone history reduced it to 7.499 and adding merchant history to 7.465. Recent demand contributed much more than extra tuning. A CPU comparison took about 98 seconds and 1,045 MiB peak resident memory in the training process. There was no demonstrated need for GPU infrastructure.

See the [fold baselines](../evidence/baseline.json), [search and ablations](../estimator/choice.json) and [confirmation](../evidence/confirm.json). Selection was fixed in d48944a. Confirmation did not feed back into choices. The [refit](../evidence/refit.json) used 499,976 development labels. The last 24 were still pending.

## Sealed test

The model and [evaluation files](../evidence/freeze.json) were frozen in 02b43b0. All 136,000 estimates and [comparator fingerprints](../evidence/receipt.json) were committed at 3c247ce before scoring. Predictions are in minutes to six decimal places. Both scorers check keys and digests. The [independent scorer](../evaluation/judge.py) recomputes the median from development completions without running any estimator.

| Population | Median | Mean | Ridge | Model | Model − actual, mean | P90 absolute | Under by >10 min |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 16.517 | 16.426 | 9.506 | **8.589** | −2.04 | 17.67 | 17.74% |
| Ordinary | 13.174 | 13.456 | 7.761 | **7.311** | −0.73 | 15.28 | 13.98% |
| Festival | 22.638 | 21.864 | 12.701 | **10.929** | −4.46 | 23.45 | 24.64% |

The festival averaged 6,862 orders a day against 4,189 otherwise. The fraction flagged gridlock rose from 21.56% to 52.83% of all orders including missing readings. Mean delivery time rose from 47.01 to 61.02 minutes. Model MAE rose by 3.62 minutes. All seven weekday comparisons went in the same direction, from +0.66 to +9.47 minutes against ordinary orders of the matching weekday. A tree can recognize busy periods while still failing to extrapolate beyond its observed range. The shift combines demand, route conditions and missingness, so this comparison cannot separate their effects.

The model beat both the median and ridge on 28 of 28 dates. Resampling whole paired days 2,000 times with order-count weighting gave a descriptive 2.5–97.5 percentile range of 6.34–9.79 minutes saved against median and 0.55–1.34 against ridge. Adjacent days may be dependent. Seven shifted dates describe just one event. These ranges do not measure the uncertainty of the data-generating assumptions.

### How concentrated were the misses?

Reading the existing [daily aggregates](../evidence/score.json) after scoring, the festival contributed **11,837 of 24,132** arrivals more than ten minutes after the estimate. That is 49.1% of these misses on 35.3% of orders. Within the event the late rate ranged from 17.11% on May 16 to 36.45% on May 18. On the latter date, 9,847 orders and 63.8% gridlock coincided with 16.83 minutes MAE and −10.90 minutes mean bias. Averaging the entire week conceals that spike. These dates were identified descriptively after scoring. No dates were dropped and no estimate was adjusted.

[Daily chart](daily.png) · [Count checks](../tests/test_evidence.py) · [Separate serving verification](../review/protocol.md)

## Where to investigate

| Overlapping slice | Orders | Mean actual | MAE | Mean bias | Under by >10 min |
|---|---:|---:|---:|---:|---:|
| Missing prep quote | 7,699 | 62.00 | 12.20 | −5.05 | 26.82% |
| Two or more active orders | 29,609 | 67.71 | 11.96 | −4.32 | 27.59% |
| Gridlock | 44,340 | 66.63 | 11.84 | −4.60 | 26.99% |
| At least 8 km | 16,257 | 70.60 | 11.07 | −3.06 | 24.04% |
| Lunch or dinner peak | 91,385 | 56.31 | 9.50 | −2.60 | 20.30% |

Zone MAE ranged from 7.51 in zone 7 to 10.48 in zone 4. Only 48 orders had no previous arrival from the same merchant in the seven-day window. Do not infer strong generalization to launches. Missing quotes and high load concentrate harder deliveries. They are signals for triage, not causal effects. The [full report](../evidence/score.json) includes daily results, every zone, adverse weather and missingness. [Operations](operations.md) translates the findings into proposed experiments.
