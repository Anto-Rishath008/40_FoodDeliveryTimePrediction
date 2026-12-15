# Architecture and trust boundaries

The host runner uses only Python's standard library, Git and Docker Compose. It checks that seal commit 9f4adf9 is an ancestor, hashes the protected sources and segregates a checkout-specific database and image. The runtime image contains Python and pinned dependencies. Batch jobs receive their code through read-only mounts. The service build copies the API, estimator modules, lookup SQL, smoke probe and refit receipt into a separate image. Raw files, credentials and model bytes stay out of the Docker build context and Git.

| Job | Can read | Produces |
|---|---|---|
| Generation and independent audit | Frozen simulation, contract and seed | Separate development CSV, quote-only CSV, protected truth and fingerprints |
| Warehouse | Development CSV and schema | Constrained PostgreSQL history, training CSV, benchmark plans |
| Fit | Model code, contract and a read-only development export | Aggregate diagnostics and a local model bundle |
| Replay | Development database and sealed quote snapshots | Temporary quote history and ordered feature rows |
| Predict | Frozen bundle and replay features | Candidate CSV, comparator CSV and receipt outside Git |
| Score | Committed predictions, comparators, replay features and protected truth | Aggregate evaluation |
| Independent judge | Verified population and committed predictions | Recomputed median and model MAE with no refit |
| Publication after fitting | Development table via admin connection, hashed quote-only CSV, read-only replay for verification | Immutable materialized base, indexed arrival feed, five-column union view, exclusive watermark |
| API and local reviewer | Verified bundle, restricted PostgreSQL role, three example quotes and published aggregate reports | Stateless estimates, history context, daily error chart and decision logs |

The training job is non-root, has no service network, generator, DB credentials, Docker socket or parent workspace mount. Its startup check rejects unexpected files, writable inputs, other network interfaces and sensitive mounts. Selection receives no orders at or beyond the confirmation origin. The model uses calendar and quote-time observations only. Even the last pending labels are excluded from fitting. Outcome-free history can include earlier validation or test arrivals.

The predictor checks the model digest before unpickling. The scorer verifies predictions and baseline digests, complete key alignment and positive finite minutes. The host checks [the freeze manifest](../evidence/freeze.json) against its historical Git object and verifies original sources, selection, receipts, predictions and reports. Regenerated scores must match byte for byte. CPU time and peak memory may differ on development reruns. The test pipeline never overwrites committed predictions.

## One order through the service

1. A 16 KiB body cap and typed snapshot validation run before SQL.
2. A reader borrows one of eight connection slots. A repeatable-read transaction checks the watermark and reads two strictly historical aggregates. Its snapshot ends before inference. Faulty connections are discarded.
3. The [scalar encoder](../api.py) expands the same fields as [the frozen matrix](../estimator/features.py). The model sees one row plus up to three requested variants. A process lock serializes short tree calls. [Verification](../review/encoding.py) checks every replay feature against the batch path.
4. The response separates point minutes, data warnings and optional sensitivity deltas. The supplementary reliability study runs offline in isolated jobs. No risk model or additional history is needed by the service.

The service image also includes the local UI, protocol and aggregate evidence. The API selects the serving schema explicitly. The fitted model only consumes the original feature columns. The server adds dates, history completeness and festival context to the response separately. A new arrival batch has no route to training, scoring or the committed CSV through the runner. The publication job is a privileged local maintenance operation. The API has no ingestion endpoint.

These controls separate ordinary workflows. An administrator with the seed and source can reconstruct the data or bypass the runner. Do not unpickle arbitrary artifacts or deploy this simulation as a public delivery service. Review [the protocol](protocol.md), [database details](database.md), [API](api.md) and [runbook](runbook.md).
