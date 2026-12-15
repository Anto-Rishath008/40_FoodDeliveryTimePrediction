# Serving acceptance checks

Scope is engineering after scoring. No tuning, calibration or fitting against
evaluation populations. Use the original release bundle, quote-only replay and
the existing sample of one order per six-hour block. Comparisons are local.

## Decision before timing the candidate

1. Preserve the original artifacts and tests. Require exact parity on all six SQL
   features and every encoded column on all 136,000 replay rows, and 112/112
   HTTP matches to the submitted precision. Every example's sensitivity result
   must agree with a separate valid request. Reject stale or out-of-range scenarios.
2. Preserve strict windows, duplicate handling and atomic watermark updates.
   Require an overlapping reader to see the consistent old state without waiting
   for commit. Competing writers must serialize. Verify rollback, retry, denied
   feed access, real batch visibility and unchanged historical predictions.
3. Use the saved efd643d baseline measured by [load.py](load.py). Require lower
   median two-event append time and lower 95th percentile HTTP latency at both
   one and eight clients, with throughput at least as high and zero mismatches.
   Measure the old and new feature and model paths on identical snapshots
   separately. Require a lower median for the new path. Keep index claims tied
   to actual plans. SQL lookups alone may cost more for a two-source read.
4. Require clean-clone checks, digest equivalence, smoke tests, lint and a review
   of staged contents. Publish only to the verified private origin. Check remote
   CI after the push. Do not infer organizer acceptance from engineering checks.

The original full verification reached the HTTP smoke test after checking the
database. It exposed a float in the workload scenario. Preserve strict integer
validation and correct the output type before timing. These checks govern the
remaining release decision. The baseline and initial parity observations were
already available when this note was written.
