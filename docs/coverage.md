# Track B acceptance checklist

Rows map to the five-page Track B brief (B) and common submission guidance (G). B specifies self-generated data and a sealed evaluation. Those track-specific instructions govern where G describes supplied data and a 17:00 test release. Rows group related evidence and carry no scoring weights.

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
| 12 | B1–3 live features, binding and parity | [All 136,000 SQL rows](../review/incremental.json), [time boundaries](../warehouse/checks.py), [HTTP sample](../review/parity.py) | Verified |
| 13 | B3 robust service, errors and logs | [API](../api.py), [tests](../tests/test_api.py) | Verified |
| 14 | B3 docs, health, version and API smoke | [Contract](api.md), [live probes](../smoke.py) | Verified |
| 15 | B3 secret handling and pinned dependencies | [Example](../.env.example), [pins](../requirements.txt), generated local passwords. History pattern checks have limits | Checked |
| 16 | B3,5 one-command reproducibility and automated tests | [Runner](../run.py), [runbook](runbook.md), clean-clone verification | Verified |
| 17 | B3,5 README and engineering docs | [Index](../README.md), [limits](limitations.md) | Verified |
| 18 | B4–5, G14–15 AI disclosure and attribution of recorded work | [AI usage](../AI_USAGE.md), Git history and README. Full-team participation is separate | Documented |
| 19 | B2 actual additional data-layer instruction | [Proposed adaptation](../warehouse/pressure.sql) measured, official change unknown | Open |
| 20 | B5 required starter lineage and exact CSV template | Independently created repository. One prediction per key verified. Starter derivation absent and header provisional | Open |
| 21 | B4–5 track lock, form, deadline and reviewer access | Repository correction requested. Organizer confirmation and private access unverified | Open |
| 22 | B4–5 genuine commits from all assigned members | One Git author. Team consolidation unresolved | Open |

## Stretch evidence

| Item | Evidence | Status |
|---|---|---|
| B2 physical monthly partitions | [Pruning and plans](../evidence/partitions.json) on a disposable 636,000-row projection, [trade-offs](database.md) | Demonstrated |
| B2 materialized serving | [Projection](../warehouse/serving.sql), [batch update](../warehouse/ingest.py), [measurements](../review/incremental.json) | Implemented |
| B3 app packaging and push CI | [Dockerfile](../Dockerfile), [Compose](../compose.yaml), [workflow](../.github/workflows/check.yml) | Implemented |
| B3 hosted URL | Local reviewer only. The private repository requires no third-party deployment | Omitted |

## Timing and eligibility

The dated hiring plan and placement notice describe a virtual window from December 14 at 18:00 to December 15 at 18:00 IST. The allocation message invited work to start but printed December 14 at 18:30. A reported correction to December 15 at 18:30 remains unverified. B4 reserves the build for the event day and G describes an on-campus schedule with date unconfirmed. The repository history records work during the dated virtual window, including the evening of December 14. No explicit resolution of the conflicting instructions is on record.

The team target is December 15, 2026 at 17:00 IST. Use the last main commit strictly before 18:00 IST. No later allowance is assumed. The repository alone cannot prove registration, conduct, individual understanding, reviewer access, submission or organizer acceptance.
