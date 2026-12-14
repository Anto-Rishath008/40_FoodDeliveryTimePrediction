# Track B acceptance checklist

Rows map to the five-page Track B brief (B) and common submission guidance (G). Each engineering row counts once. This is an implementation checklist, not a predicted judging score. External checks stay open until confirmed.

| # | Requirement | Evidence | Status |
|---:|---|---|---|
| 1 | B1,3 synthetic provenance, all quote fields, realistic noise | [Data contract](../DATA.md), [generator](../synth/generate.py) | Verified |
| 2 | B1,3 later ≥15%, fingerprints before fitting | 9f4adf9, [audit](../synth/audit.py), [tests](../tests/test_seal.py) | Verified |
| 3 | B1–2 Level 1 cleaning, typed constrained load | [Schema](../warehouse/schema.sql), 500,000 rows and invalid-write checks | Verified |
| 4 | B1–2 naive and regression validation | [Rolling MAEs](../evidence/baseline.json) | Verified |
| 5 | B1–2 Level 2 SQL windows and explicit past frames | [SQL](../warehouse/windows.sql), [boundary tests](../warehouse/checks.py) | Verified |
| 6 | B1 compare and tune | [Eight experiments](../estimator/choice.json), [confirmation](../evidence/confirm.json) | Verified |
| 7 | B1,4 sealed results, MAE and comparator | [Predictions](../predictions.csv), [independent score](../evidence/judge.json) | Verified |
| 8 | B2 changed demand and traffic, separate festival assessment | [Shift and errors](evaluation.md) | Verified |
| 9 | B1 Level 3 drivers and operations brief | [Permutation check](../evidence/confirm.json), [one page](operations.md) | Verified |
| 10 | B1–3 appropriate store, schema and partition design | [Design](database.md) | Verified |
| 11 | B2–3 indexing measurements and actual plans | [Before and after](../evidence/plans.json) | Verified |
| 12 | B1–3 live features, binding and parity | [Lookups](../warehouse/live_zone.sql), [tests](../warehouse/checks.py) | Verified |
| 13 | B3 robust service, errors and logs | [API](../api.py), [tests](../tests/test_api.py) | Verified |
| 14 | B3 docs, health, version and API smoke | [Contract](api.md), [live probes](../smoke.py) | Verified |
| 15 | B3 secret handling and pinned dependencies | [Example](../.env.example), [pins](../requirements.txt), Git scans | Verified |
| 16 | B3,5 one-command reproducibility and automated tests | [Runner](../run.py), [runbook](runbook.md), clean-clone verification | Verified |
| 17 | B3,5 README and engineering docs | [Index](../README.md), [limits](limitations.md) | Verified |
| 18 | B4–5, G14–15 AI disclosure, real contributor breakdown | [AI usage](../AI_USAGE.md), Git history and README | Verified |
| 19 | B2 actual additional data-layer instruction | [Proposed adaptation](../warehouse/pressure.sql) measured, official change unknown | Open |
| 20 | B5 required starter lineage and exact CSV template | Independent private checkout and provisional header | Open |
| 21 | B4–5 track lock, form, deadline and reviewer access | Organizer and participant confirmation needed | Open |
| 22 | B4–5 genuine commits from all assigned members | Only one confirmed author. Team consolidation unresolved | Open |

Engineering coverage is 18 of 18. Including the four unresolved acceptance checks it is 18 of 22 (81.8%). Optional deployment and stretch features do not contribute to this count.
