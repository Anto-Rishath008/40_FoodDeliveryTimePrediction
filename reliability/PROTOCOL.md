# Prospective study of uncertainty and residual learning

Registered against efd643d61556c230efb3582f825576060fddab86. This is supplementary.
No original samples, secondary samples, exposed validation sets, private generator
mechanisms or outcome summaries enter any fit, calibration, threshold or selection.
Use the unchanged generator and partitioner only as a black box. No seed choice,
hyperparameter search, refitting on calibration, test-time feedback or production change.

## Independent seal and timing

Commit this protocol, the exact seed and split script and the full forecast and scoring
code before generating anything. For each i in 1, 2, 3, use the first four bytes of
SHA256(ASCII("eta-reliability-v1/" + full parent SHA + "/" + i)), unsigned big endian.
Reject collisions with each other and all four earlier seeds. Keep original serialization.
Commit hashes of all three populations and the split counts before any fit. Run prediction
in a separate process with only code, historical rows, manifests and unlabelled future
quotes mounted. Commit all forecast hashes before opening any future outcomes. Score
the prespecified contrasts once, report failures, never change a recipe after unsealing.
A replay only checks reproducibility.

Each trial has 500,000 historical orders, followed by 136,000 test orders (21.38%).
Use days [0,98) for fitting, [98,112) for calibration and [112,140) for evaluation
relative to 2025-01-06 00:00 IST. Require completion strictly before the next boundary,
rounding duration to milliseconds. Retain every test quote. All predictors use the same
available fields at acceptance and quote history strictly before it, including unlabelled
arrivals. Exclude all ties. IDs for alignment or history grouping only. No festival or
absolute date feature. The festival slice [126,133) is for reporting only.

## Fixed contrasts

- Refit the selected histogram recipe, the earlier relative-demand robust spline and a
  new spline plus residual LightGBM correction. Include the fitting median. Use the
  original six-history matrix for the histogram and residual learners. The spline uses
  the same raw information and its existing richer aggregates. Compare the correction
  directly to the spline to isolate the objective. Fit additive trees on training
  residuals from that spline only. L1, 100 steps, 15 leaves, rate 0.06, minimum leaf
  200. Floor point estimates at 0.01 minute.
- On spline residuals fit 0.1 and 0.9 quantile trees using those same settings.
  Order the endpoints. Compare raw bounds, a split conformal correction using the
  larger signed endpoint violation, and a constant radius using absolute spline errors.
  Both corrections use sorted calibration score rank ceil(0.8*(n+1)), one based.
  Respect the physical zero lower limit. Check for crossed corrected intervals.
- Separately estimate the risk of arriving over ten minutes after the spline ETA.
  Fit binary trees with the same settings on training cases. Compare a constant
  calibration prevalence, raw scores and an isotonic map fitted on calibration only.
  Report Brier losses, mean score, event frequency and count-weighted absolute gaps
  in ten fixed equal-width bins (1 belongs in the final bin). No individualized promises.
- A quote-only demand alert fires above the training 95th percentile (higher order
  statistic) of prior-hour zone arrivals for the same zone and hour IST. Measure alert
  frequency and performance during normal and festival periods. This is a stress flag,
  with no accuracy guarantee.

## Decisions fixed before data

No winner selection or promotion on test. Evaluate the sole new point challenger by
pooled order-weighted MAE. A material gain requires at least 0.02 minute over the
spline, positive savings in all trials, lower paired 95% endpoint above zero and
no ordinary or festival loss over 0.05 minute. Resample four whole weeks within
each trial with replacement, 10,000 draws, NumPy default_rng(72131), percentile
limits on pooled savings. This is descriptive with only three festival weeks.

Report interval coverage, mean width, lower and upper miss rates and mean interval
score (width plus ten times distance outside). Require improved score over constant
radius and 78–82% coverage overall and in each reporting group. Require Brier below
constant and ECE at most 0.02 in the same groups for the isotonic estimate. Groups
are ordinary, festival, missing prep, unassigned rider, alert and no alert. Report
per-trial totals. Any failure rules out reliance on the corresponding uncertainty
estimate. Temporal dependence, incomplete labels and shift undermine exchangeability.
Publish an honest negative result if reproducible. Stop after these fixed contrasts.
