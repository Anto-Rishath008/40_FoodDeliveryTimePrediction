# Independent ETA protocol v1 | Team 40, Track B

Local research only. Parent 6c6f8fa1f921a1a945eeaf0744518a0820daa17d.
No merge, publication, submission, change to release artifacts, official scoring or database jobs.
Never open official future inputs, outcomes, predictions, residuals, score reports or use their metrics.
The only empirical source during discovery is the existing 500k development population
(SHA256 6050f4979a09c1ce94e6239642380cc718be877d0cf7b3fd0167ee29269e37b8)
and its development-only feature export for parity. Inspect neither simulator mechanisms nor latent values.
Order keys for alignment only. No seed search, inverse simulation, synthetic-law features or date lookup.
Commit protocol and independent population definition before any statistics or fit.

## Discovery

All original development days were previously used. Treat **all** development checks as exploratory.
Expanding origins 56,70,84,98 days after 2025-01-06 00:00 IST. Fit only on earlier acceptances
completed strictly before origin, using millisecond-rounded duration. Score all acceptances in the
next 14 days, allowing labels to mature for evaluation only. No retraining inside folds.
Use only quote inputs and quote history strictly before the current timestamp, excluding ties.
Learned merchant effects may use mature training labels during fitting, never online feedback.
No validation labels in preprocessing, features, early stopping or within-fold calibration.
All methods share rows, quote scope and minimum prediction 0.01. No tail trimming or metric changes.
Primary metric = pooled, order-weighted mean absolute error in minutes. Also report per-fold MAE.
Comparator = unchanged selected release recipe refitted per origin (estimator/choice.json,
estimator/features.py and estimator/trees.py, same fit seed, all six SQL history fields).
Include a naive median. Audit SQL parity on development.

Screen on origin 84 or a training-only subset. Prioritize feature information and extrapolation,
loss robustness, partial pooling and diverse models over large searches. Promote promising models
and informative controls to all four origins. Fixed blends allowed, no fitting to held-out predictions.
Stress slices on development = gridlock or storm, missing prep, high demand (arrivals_60 >= training
90th percentile per fold). Report slice sizes and paired errors. Analyze residual variation and
learning curves without claiming a known Bayes floor.

Select the lowest pooled MAE across full runs improving incumbent by >=0.020 min,
winning >=3/4 folds, no fold loss >0.020 and no pooled stress slice loss >0.10 min.
Break ties within 0.002 min of best eligible by lower measured full-validation prediction time
(excluding shared preparation). If none eligible, freeze lowest MAE challenger for diagnosis only.
End discovery after two successive distinct refinements gain <0.005 min each over best full run
once representation, objectives, and at least two model families have been tested, or 24 full
challenger runs, or 09:25 IST Dec 15, whichever comes first. Budget remaining time for confirmation
and reporting, leaving hours before the conservative 17:00 submission target.

## Untouched secondary evaluation

No unused original block exists. Use three **new** independent full populations only after committing
one final recipe, selection record, prediction and scoring code. For i in 1,2,3 use
int.from_bytes(SHA256(ASCII("eta-secondary-v1/" + full_parent_SHA + "/" + str(i)))[:4],"big")
as the sole replacement of protocol.json seed. Use the unchanged parent synth.generate.generate
and synth.split.partition as black boxes with original serialization precision. Fail on collisions,
schema or split mismatch. Never draw the original seed or screen, replace or drop replications.
These data do not exist during development. No reruns for performance. Each world's own first
112 days is training history for both recipes (mature rows only), remaining 28 days are its
untouched secondary holdout. This tests recipe transfer, not the shipped fitted weights.
Keep new future targets out of prediction processes. Save and hash all aligned prediction files
for all worlds before scoring any. One paired evaluation of the locked pair only, no tuning,
calibration or model changes after opening. Log technical failures and preserve locks.

Report pooled, per-world and ordinary vs festival [126,133) MAE. Positive saving = incumbent MAE
minus challenger MAE. Relative reduction = saving / incumbent MAE. Predefined uncertainty check:
resample four contiguous nonoverlapping 7-day blocks with replacement within each world,
10,000 paired replicates, numpy default_rng(41971), pooled sum difference / pooled count,
percentile 95% interval. Interpret conditional on three worlds and few independent weeks.
Advance for separate engineering review only if development gate passes, pooled saving >=0.020 min,
lower endpoint >0, positive saving in all three worlds and pooled ordinary and festival losses
each <= incumbent +0.050 min. Otherwise retain release. No promotion to production here.

Record wall times, hardware, warm inference (batch and single-row model with ready features,
exclude database/network), evidence of split/feature integrity and limitations. Restrict
temporary data and model files to the isolated ignored workspace.
