# Quote API

After launch use [interactive OpenAPI](http://127.0.0.1:8040/docs) or [the JSON contract](http://127.0.0.1:8040/openapi.json). The service is loopback only.

| Endpoint | Behavior |
|---|---|
| GET /health | HTTP 200 with status and history cutoff if the model and a nonempty readable order table are available. Otherwise 503 |
| GET /version | Current Git commit SHA and verified bundle SHA-256 as model_version. Returns 503 when unloaded |
| POST /predict | One JSON quote. Returns predicted_delivery_minutes from acceptance, model_version and warnings |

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

Omit missing optional readings or send null. Unknown categories, targets and extra fields receive 422 with field locations and messages. Model, history or inference failures return 503. No default estimate hides a failed dependency. Logs give model version, estimate, elapsed milliseconds, missing count and warnings without a request body.

History ends at 2025-04-28 00:00 IST. Earlier requests get historical_replay because the trained weights may already reflect that period. Later requests get stale_history because this demonstration does not ingest new arrivals. Missing data, empty zone history or a new merchant produce missing_snapshots, cold_zone or cold_merchant. This endpoint never inserts a request. The separate held-out replay includes previous arrivals during the evaluation period.
