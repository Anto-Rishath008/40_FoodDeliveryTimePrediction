# Competition handoff

Keep main at `6c6f8fa`. No production file changes are required to review the ZIP. If supplementary
material is permitted, reference the local audit branch or attach the ZIP only after approval.
Keep the official predictions and score as the sole submission results. The ZIP contains a subset
of the repository for independent research review and does not launch the production application.

## Provenance and review files

| Commit | Purpose | Files |
|---|---|---|
| `6c6f8fa` | Unchanged production parent | Existing repository |
| `4654df6` | Preregistration | research/PROTOCOL.md |
| `8fdcfab` | Selection, experiments and frozen scoring code | research/{additive,blends,choose,context,data,diagnose,experiment,locked,neural,pressure,secondary,test_research}.py and research/{development,diagnostics,parity}.json |
| `8d6aca7` | Forecast lock | research/predictions.lock.json |
| `9564e5a` | Secondary results | research/secondary_results.json |
| `410d5e7` | Candidate handoff | research/{REPORT.md,REPRODUCE.md,audit.py} |
| `6ad9934` | Independent audit, replay and SQL prototype | research/supplement/{db,development,online,package,parity,recheck,verify}.py, {lookup,state}.sql, {development_check,online,parity_check,verification}.json |
| ZIP source in MANIFEST.json | Reviewer notes | research/supplement/{REVIEW,INTEGRATION}.md |

The commits form a chain. The exported package is sufficient for the secondary comparison.
The original development arrays are local and excluded. In the research Git worktree run
`python research/audit.py` to check the provenance chain. Author-side replay of cached validation
scores uses `python research/supplement/development.py PATH_TO_DEV_CACHE PATH_TO_DEV_SQL_CSV`.
The audit worktree can rebuild the allowlisted ZIP with `python research/supplement/package.py`.

## If a future deployment is authorized

No commit above is a deployable replacement. The following changes need separate implementation,
tests and a new model version.

1. Keep the selected feature and fitting logic from research/{additive,context,data,pressure}.py
   with research/locked.py as the reference. Separate it from research runners. Replace absolute
   day bounds and second truncation with precise bounded history. Reject missing or reordered
   features, nonfinite predictions and unsupported input combinations.
2. Extend warehouse/{serving.sql,ingest.py,serve_history.py,reader.sql} for historical weather and
   active orders, a 56-day merchant lookback, 14-day volume prefixes, completed intervals and
   atomically refreshed state. Use research/supplement/{state,lookup}.sql as prototypes. Restrict
   read access to quote-only data. Preserve warehouse/{live_zone,live_merchant}.sql for the release.
3. Add a separately versioned estimator and support profile beside estimator/{train,refit,features}.py
   and review/support.py. Add digest validation, freshness checks and explicit fallback routing in
   api.py. Wire new artifacts separately in Dockerfile, compose.yaml and run.py. Keep original
   receipts, review/support.json, evidence/, seal.json, model bundle and predictions.csv unchanged.
4. Extend tests/{test_api,test_features,test_ingest,test_time,test_support}.py and review/parity.py
   with concurrent refresh, fractional timestamps, cold starts, extreme inputs and deployment
   latency checks. Require prospective evidence before changing the submission or default route.
