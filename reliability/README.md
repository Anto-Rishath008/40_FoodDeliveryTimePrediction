# What happens when orders surge?

**Supplementary experiment only.** The [official score](../evidence/judge.json) stays at
8.589 minutes. In three new synthetic populations the strongest warning sign was a
concentration of late arrivals in unusually busy zones. When the preceding hour exceeded
the training 95th percentile for the same zone and hour, **27.85%** of orders arrived
more than ten minutes after the spline estimate, versus **14.21%** without an alert.
Alerts fired for 3.30% of ordinary orders and 33.72% in the festival period. This
diagnostic needs no outcomes at quote time. It identifies a group worth reviewing.
It cannot tell dispatch how much time an intervention would save.

## Does another model help?

All rows below use an identical 98-day fitting horizon. The histogram and spline
recipes were refitted here. The hybrid adds a small L1 gradient-boosted correction to
the spline. The primary comparison is hybrid against spline.

| Test period | Orders | Training median | Histogram | Spline | Hybrid |
|---|---:|---:|---:|---:|---:|
| Ordinary | 262,722 | 13.1437 | 7.3441 | 7.2505 | 7.2479 |
| Festival | 145,278 | 21.8825 | 10.2412 | 9.6538 | 9.6467 |
| All | 408,000 | 16.2554 | 8.3757 | 8.1063 | 8.1020 |

These are order-weighted MAEs in minutes. The hybrid saved **0.255 seconds per order**
over the spline (paired week bootstrap 95% interval 0.146–0.383 seconds). All three
trials improved. This misses the preregistered minimum of 1.2 seconds. Added tree
inference and extra historical state are hard to justify. These trials use different
orders and fewer fitting days than [the prior comparison](../docs/research/README.md).
Comparing scores across studies would confound the method with the data.

## Would a delivery window help?

The fixed-radius band uses absolute calibration errors. The adaptive band learns
the lower and upper deciles of spline errors, then takes a single split conformal
correction from separate calibration orders. Scores reward narrow intervals and
penalize misses by ten times the distance outside. Lower is better.

| Method | 80% target coverage | Mean width (min) | Mean interval score |
|---|---:|---:|---:|
| Fixed radius | 77.87% | 23.28 | 40.475 |
| Raw quantiles | 79.71% | 25.02 | 37.146 |
| Corrected quantiles | 79.86% | 25.09 | 37.145 |

The adaptive model improved the score. The final correction contributed little.
In alerted orders, coverage rose from 59.27% with fixed radius to 76.52% after
correction. Even a 35.60-minute average window missed the 78–82% acceptance band.
13.58% of alerted orders exceeded its upper limit. No interval was deployed.

## Does the risk estimate hold up?

Risk means arriving over ten minutes after the **research spline** ETA. Brier loss
was 0.13554 for a constant calibration-period frequency, 0.12945 for the raw
classifier and 0.12943 after isotonic recalibration. Overall, the mean recalibrated
estimate was 15.76% and the observed rate was 16.14%. Expected calibration error
(ECE) weights absolute gaps by order count in ten equal probability bins.

| Group | Orders | Corrected coverage | Width (min) | Mean risk | Observed | ECE (percentage points) |
|---|---:|---:|---:|---:|---:|---:|
| All | 408,000 | 79.86% | 25.09 | 15.76% | 16.14% | 0.54 |
| Ordinary | 262,722 | 80.49% | 23.06 | 14.02% | 13.70% | 0.32 |
| Festival | 145,278 | 78.73% | 28.77 | 18.91% | 20.55% | 1.72 |
| Missing prep | 22,728 | 78.64% | 29.53 | 19.69% | 20.33% | 1.02 |
| Unassigned | 45,688 | 78.38% | 31.98 | 21.94% | 23.34% | 2.07 |
| Demand alert | 57,657 | 76.52% | 35.60 | 24.63% | 27.85% | 3.44 |
| No alert | 350,343 | 80.41% | 23.37 | 14.30% | 14.21% | 0.19 |

Groups overlap. Unassigned and alerted orders exceeded the two-point ECE limit.
The highest bin illustrates why the pooled result is insufficient. Its 126 orders
averaged 99.9% estimated risk and only 51.6% observed. Sparse extreme scores deserve
particular caution. The service exposes no such probability.

## Evidence and reproduction

1. [Protocol](PROTOCOL.md) at `dd99211` fixed three hash-derived seeds, the holdout,
   contrasts and gates. Code at `53467bd` initially stopped because the partitioner
   returned a fourth metadata object. `caaf904` discards that object. All three
   already-written trial-one CSV hashes matched after restart. No fit had run.
2. [Seals](inputs.json) at `e90b643` cover 500,000 earlier rows and 136,000 later
   quotes per trial. Fit on days 0–97 and calibrate on days 98–111 with strict
   completion cutoffs. The three runs excluded 48, 71 and 50 pending labels.
   Features use quote-time information and strictly earlier arrivals only.
3. Forecast containers had no network, generator or future labels.
   [Hashes](forecasts.json) at `8f3c99d` preceded [scoring](results.json) at
   `a600bed`. One full replay matched inputs, forecasts and aggregate results
   byte for byte on Linux amd64. The weekly resampling treats each trial separately.
   Three festival weeks, shared simulation assumptions and time dependence limit
   generalization. There is no guarantee of exchangeable observations or conditional coverage.
4. From a full clone, run `python reliability/check.py` to verify ancestry,
   arithmetic and decisions with Git and Python 3.10+. Optional
   `python reliability/replay.py` reruns the whole study in the pinned Docker
   runtime. It uses ignored `.work/reliability/` storage, leaves the database alone
   and requires exact digests. Floating-point differences on other platforms may
   stop a replay. No new package or GPU is needed.

## Method choices

[Uber's DeepETA](https://www.uber.com/us/en/blog/deepeta-how-uber-predicts-arrival-times/)
motivated testing a residual correction. We used the existing spline because there
is no route planner in these quotes. [DoorDash's probabilistic ETA work](https://careersatdoordash.com/blog/improving-etas-with-multi-task-models-deep-learning-and-probabilistic-forecasts/)
motivated evaluating uncertainty separately from the point metric. We used
[LightGBM objectives](https://lightgbm.readthedocs.io/en/latest/Parameters.html),
[conformalized quantile regression](https://arxiv.org/abs/1905.03222) and
[isotonic calibration](https://scikit-learn.org/stable/modules/calibration.html).
[Exchangeability limits](https://arxiv.org/abs/2202.13415) motivated explicit stress
checks. External systems use different inputs and targets. We make no ranking claim.
