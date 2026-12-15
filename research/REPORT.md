# Team 40 · Track B · Independent ETA research

**Advance the zone-adjusted robust spline to engineering review. Keep production at 6c6f8fa.**
The frozen challenger reduced order-weighted MAE by **0.3271 minutes (19.6 seconds, 3.80%)**
across 408,000 future orders in three new synthetic populations. The paired weekly bootstrap
95% interval for the saving was **0.1003 to 0.5511 minutes**. This measures transfer of two
refitted recipes. The original official evaluation remains separate.

## Independent confirmation

| Population | Orders | Release recipe MAE | Challenger MAE | Reduction |
|---|---:|---:|---:|---:|
| All | 408,000 | 8.6117 | 8.2846 | 3.80% |
| Ordinary | 264,104 | 7.5103 | 7.4151 | 1.27% |
| Festival | 143,896 | 10.6332 | 9.8804 | 7.08% |
| Replication 1 | 136,000 | 8.5159 | 8.1772 | 3.98% |
| Replication 2 | 136,000 | 8.2154 | 8.0524 | 1.98% |
| Replication 3 | 136,000 | 9.1038 | 8.6241 | 5.27% |

The challenger won all 12 weeks and both slices in every replication. Festival orders were
35.3% of rows and supplied 81.2% of the net saving. The shift still raised challenger MAE
by 2.47 minutes. Estimates depend on the traffic mix and this simulator. The interval
resamples four weeks within each replication, with 10,000 paired draws. Only three festival
weeks were observed. Generalization to other events or real deliveries remains untested.

## Development search

Four expanding origins at days 56, 70, 84 and 98 covered 251,496 common future orders.
Each fit excluded labels still pending at its origin. Each validation included every acceptance
over its next 14 days after outcomes matured. Lower MAE in minutes is better.

| Approach | Pooled MAE | Fit seconds, four folds |
|---|---:|---:|
| Training median | 13.1925 | 0.02 |
| Release histogram boosting, absolute loss | 7.4349 | 17.3 |
| LightGBM, squared loss | 7.4498 | 9.6 |
| LightGBM, absolute loss | 7.4228 | 14.3 |
| LightGBM, absolute loss plus quote context | 7.4031 | 28.5 |
| LightGBM, context plus completed interval counts | 7.3949 | 46.4 |
| Robust additive spline with interactions | 7.3551 | 12.8 |
| Neural network, smoothed absolute loss | 7.3506 | 27.2 |
| Equal average of preceding two models | **7.3428** | 40.0 combined |
| Zone-adjusted robust spline | **7.3436** | 13.9 |
| Neural network learning both location and scale | 7.3467 | 28.0 |

The chosen spline won four folds, saving 1.23% over the release. It used strictly earlier
merchant prep, zone and city conditions, completed quarter-hour demand relative to each
zone's trailing share, and piecewise effects interacting with trip length, vehicle and missing
inputs. Eight weighted ridge solves approximated median regression. The blend led by
0.00088 minutes. The preset 0.002-minute tie rule selected the faster spline (0.130 vs
0.235 seconds across validation batches). Neither final refinement gained 0.005 minutes
over the blend, triggering the planned stop. Only the selected pair entered confirmation.

**Screen only**, day 84, same 62,734 rows, release 7.4499. LightGBM Fair scored 7.4391 and
Huber 9.0799 at the tested settings. The neural network scored 7.4425 with release inputs,
7.3703 with compact context and 7.3707 without zone indicators. The spline without demand
history scored 7.6113. These are single-fold comparisons. The full runs above include their
screening fold where applicable.

## Bottlenecks and headroom

* More suitable representations and smooth interactions helped, particularly on trips over
  12 km (11.675 to 11.147). Pooled stress MAE improved in gridlock or storms (8.814 to 8.689),
  missing prep (8.569 to 8.332) and high demand (9.914 to 9.751).
* Conditional variation dominates the remaining evidence. MAE was 6.27 with zero active
  orders and 12.97 with four, despite median residuals within 0.14 minutes of zero in both.
  The 90th percentile absolute error was 15.29 minutes overall. Incomplete quotes had MAE
  8.20 vs 7.13 for complete quotes. Those groups differ in workload, so the gap cannot
  identify the causal value of restoring missing data.
* In 61,270 disjoint pairs matched on recorded traffic, vehicle, weather and active orders
  with narrow distance, prep, rating and demand bins, actual durations differed by 9.45 minutes
  on average and predictions by 1.48. Matches remain approximate. Unobserved conditions,
  measurement error and genuinely random variation cannot be separately identified.
* On day 84, using 7, 21, 42 and 84 recent days of labels yielded 7.3879, 7.3664, 7.3602
  and 7.3591. Benefits flattened with more of the same history. No defensible numerical
  error floor follows. Direct queue, dispatch and route observations would be more informative
  follow-up tests than another broad parameter search.

## Cost, integrity and release decision

On an i9-13980HX with eight CPU threads and an RTX 4070 Laptop GPU for neural trials,
summed development fit timers were 239 seconds excluding duplicate screens, the reused
blend and diagnostics. Some jobs overlapped. Median fresh-run timings across replications
were 5.21 s per candidate CPU fit and 63 ms per 136,000 predictions, versus 5.78 s and
257 ms for the release. With features ready, the median of per-run warm single-row medians
was 0.046 ms vs 2.28 ms. Computing the candidate's extra features across 636,000 quotes
took a median 1.75 s. No live database or HTTP latency is included.

The original development data had already been used. [Preregistration](PROTOCOL.md) at
`4654df6` preceded analysis. [Selection and code](development.json) froze at `8fdcfab`
before any new populations existed. Only the hash-derived seed varied in the unchanged
simulator. Each run used 500,000 historical and 136,000 future orders. All six history fields
[matched SQL](parity.json) on all 500,000 original development rows, including timestamp ties.
The forecast process received no future labels. [Prediction hashes](predictions.lock.json)
were committed at `8d6aca7` before the single [secondary score](secondary_results.json)
at `9564e5a`. Process separation was local and procedural. No official future outcomes,
residuals, metrics or predictions were used.

**Decision** — All locked gates passed. Keep the submission unchanged. Engineering review
should validate the 196-column feature pipeline, permissions for additional quote history,
live SQL parity, latency and behavior under unsupported loads before deployment. A future
model change requires new untouched evidence. See the [diagnostics](diagnostics.json) and
[reproduction guide](REPRODUCE.md).
