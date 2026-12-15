# Quote API

After launch use [interactive OpenAPI](http://127.0.0.1:8040/docs) or [the JSON contract](http://127.0.0.1:8040/openapi.json). The service is loopback only.

| Endpoint | Behavior |
|---|---|
| GET / | Local reviewer with editable examples and an evaluation tab. The page loads its assets and three synthetic cases under /ui/ |
| GET /evaluation | Published daily and aggregate results, festival day offsets and development permutation measures |
| GET /health | HTTP 200 with status, model_cutoff and history_cutoff for a loaded model and readable, published history. Otherwise 503 |
| GET /version | Current Git commit SHA and verified bundle SHA-256 as model_version. Returns 503 when unloaded |
| POST /predict | One JSON quote up to 16 KiB. Returns predicted_delivery_minutes from acceptance, model_version, warnings and history. Add ?explain=true for scenarios |

Send the [example](../example.json) with PowerShell.

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8040/predict -InFile example.json -ContentType application/json
```

On the verified bundle this example returns about 37.57 minutes. The estimate is a point prediction. It is not a promise or upper bound.

| Input | Contract |
|---|---|
| accepted_at | Required ISO 8601 date and time with T and explicit UTC offset, years 1678–2261 |
| zone, merchant_id | Required integers. Zone 0–11, merchant 0–2,147,483,647 |
| distance_km | Required numeric, greater than zero through 100, at most two decimals |
| prep_minutes | Optional positive quote through 240, at most two decimals |
| traffic, weather | Optional light/steady/heavy/gridlock and dry/rain/storm |
| vehicle, active_orders | Both present or both null. Vehicle cycle/motorbike/car. Integer workload 0–10 |
| rating | Optional 1–5 with up to two decimals, only for an assigned rider |

### One-order comparisons

Use `POST /predict?explain=true` with the same body. Each scenarios entry has a field, its replacement value and change_minutes (modified minus original). Each row holds time and history fixed and changes only distance (−1 km), quoted prep (−5 min) or active orders (−1). A replacement must be observed and stay in its training range. Missing inputs and infeasible reductions are skipped. A stale or out-of-range request gives an empty list. Compare each edit separately. Combined effects can differ, and changing a trip may also change other inputs in practice. These are sensitivity checks, without a causal or probability interpretation.

### Failures and warnings

The server rejects oversized bodies with 413 before JSON parsing. Omit missing optional readings or send null. Unknown categories, targets and extra fields receive 422 with field locations and messages. Model, history, reader-slot timeout or inference failures return 503. A failed database transaction discards its connection. A subsequent request can reconnect. No default estimate hides a failed dependency. Logs give model version, estimate, elapsed milliseconds, missing count and warnings without a request body.

The history object reports complete_before, arrivals_15, arrivals_60, recent_prep, busy_share, usual_prep and merchant_volume. Zone means use observed prep and reported traffic in the last hour. Busy means heavy or gridlocked. Merchant figures cover seven days. Empty averages remain null. Counts include missing readings. All lookbacks exclude the current instant.

| Warning | Interpretation |
|---|---|
| historical_replay, incomplete_lookback | Before April 28, 2025 at 00:00 IST the weights may reflect these orders. Before January 13, seven days of history are unavailable |
| festival_shift | May 12–18 IST falls inside the simulated festival. This contextual flag never adjusts the ETA |
| stale_history | Request is later than complete_before. Events at the exact request instant are always excluded, so equality is safe |
| outside_evaluation | History covers the request, but it is at or after May 26, 2025 at 00:00 IST, beyond the scored dates |
| missing_snapshots, cold_zone, cold_merchant | An optional reading is absent, the zone has no recent orders or the merchant has no recent orders |
| outside_fit_range | At least one measured input falls outside the minimum and maximum seen in the fitted development rows. The response field of the same name maps each flagged input to [min, max] and is empty otherwise |

**Why range checks matter.** With the example quote, 32 km and 100 km both produce 75.75 minutes. A tree can route both to the same leaves. The [observed bounds](../review/support.json) cover distance, quoted prep, rating, workload and all six SQL history features. Missing readings are skipped. No value is clipped and no warning enters the predictor. These marginal ranges cannot detect unfamiliar combinations or certify accuracy. After a full launch, run `python review/support.py` to [recompute the bounds](../review/support.py) from the hash-checked development export, omitting 24 pending rows. No holdout rows are used.

Initial history covers arrivals strictly before May 26 at 00:00 IST. Only the [local ingestion command](runbook.md) advances it. The endpoint never stores a quote. A stale estimate is diagnostic only. The reviewer shows observed rates from the original report. No individual risk probability or upper bound is available.
