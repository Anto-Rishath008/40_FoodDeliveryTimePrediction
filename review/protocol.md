# Post-score engineering checks

The prediction experiment ended at 3c247ce and the score was published in f53bccf. This review changes no estimator, quote field, development export, threshold for model selection, split or submitted prediction. No new fit or generalization estimate is proposed. A clean rebuild reproduces the fixed configuration.

## Acceptance before serving changes

1. Check out the historical anchors and compare every original freeze entry, prediction receipt, prediction file and result. Require exact regenerated reports on the reference build. A mismatch blocks release.
2. Measure feature agreement with the hashed replay for **all 136,000** later orders. Compare the deployed lookups using development alone and then with earlier quote arrivals available. Count rows where any of the six inputs differs, treating two missing values as equal. Verify both SQL statements, including exact decimal averages, strictly earlier frames and timestamp peers.
3. Check end-to-end HTTP estimates against the committed CSV to six decimals. Use the first order in each six-hour IST block on each of the 28 dates, chosen by timestamp then key. Keep every nonempty block. Cover period boundaries, ordinary and festival hours. No labels, outcome-dependent sampling, recalibration or model changes. Report mismatches as serving defects, never as a change in MAE.
4. Record before/after EXPLAIN ANALYZE with buffers on the full serving projection. Use the first order at or after 20:00 IST on May 12, seven warm repetitions and median plan, checking identical results. Check refresh, duplicate submission, invalid and late events, permissions and stale requests.
5. Use only already published aggregate metrics for the reviewer display and festival interpretation. The date-specific error rates describe one synthetic event. They are unsuitable as individual probabilities, confidence bounds or a prescription to pad an ETA.

The Track B brief gives 35% to results and split integrity. A format or execution failure could invalidate those results. Next in priority are reproducible point-in-time serving and error analysis, followed by a local reviewer interface. All are CPU-only. A new model would need a new protocol and an independent population. Public hosting would require an access decision and ongoing version synchronization. Neither is part of this review.
