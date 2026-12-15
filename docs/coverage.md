# Team 40 · Track B acceptance audit

**Individual entry** · Anto Rishath A · CB.SC.U4AIE23103 · GitHub `Anto-Rishath008` · One participant

This maps all five pages of the Track B Food Delivery Time Prediction brief to files in this repository. The coordinator's individual-participation update and submission routing were supplied by the participant on 15 December 2026. This replaces the three-person rule on pages 1 and 4. It does not establish acceptance of a replacement repository, a format waiver or reviewer access.

**Pass** means the implementation or evidence was checked. **Partial** identifies an implemented part with a remaining dependency. **Open** needs organizer or participant evidence. **Updated** means later coordinator instructions apply. **External** covers conduct or judging beyond a repository check. Optional items are listed separately. No checklist item awards points or certifies organizer approval.

## Reproduce from the repository

Use a full clone with Git, Python 3.10+ and Docker Compose v2 with Linux containers. From the root, choose the check you need.

| Command | What the reviewer can check |
|---|---|
| `python run.py audit` | Historical Git objects, seal, model receipt, prediction and report digests. No Docker required. |
| `python run.py judge` | Regenerate the fixed population and score the committed CSV against the training median. No estimator fitting or database. |
| `python run.py test` | Run automated tests, including split, feature, scoring, documentation and HTTP tests. |
| `python run.py verify` | End-to-end setup, database load, index and partition plans, fixed refit, replay, both scores, publication, live API and parity checks. Use a fresh checkout because setup replaces that checkout's disposable tables. |
| `python run.py` | Start the [local reviewer](http://127.0.0.1:8040/) with sample requests and the daily report. See the [runbook](runbook.md). |

The submitted evaluation is the [original CSV](../predictions.csv) and [frozen evidence](../evidence/score.json). The [earlier comparison](research/README.md) and [reliability study](../reliability/README.md) use separate synthetic populations. Neither changed the submitted estimates or the service model.

## Page 1 · Problem, data and levels

| ID | Requirement | Status and evidence |
|---|---|---|
| 1A | Predict acceptance-to-delivery minutes and explain delays | **Pass.** [Model](../estimator/refit.py), [point API](../api.py), [error analysis](evaluation.md) and [operations brief](operations.md). The official sealed MAE is 8.5885 minutes versus 16.5166 for the training median. |
| 1B | Bring public or synthetic orders with all requested fields and a minute target | **Pass.** [Data dictionary](../DATA.md) and [schema](../warehouse/schema.sql) cover distance, quoted prep, time and derived local day, weather, traffic, rating, active workload, vehicle, zone and actual minutes. Realized prep is unavailable at quote time. |
| 1C | Realistic documented generation, dev set, untouched later test of at least 15% | **Pass.** [Generator](../synth/generate.py), [split](../synth/split.py) and [seal](../seal.json). 500,000 earlier orders and 136,000 later orders, 21.38% of 636,000. All 28 test dates follow development. |
| 1D | Approximately 500,000 historical rows, own PostgreSQL Compose and schema | **Pass.** [Compose](../compose.yaml), [constrained table](../warehouse/schema.sql) and [COPY loader](../warehouse/manage.py) verify the input digest, typed columns, first and last timestamps, row count and distinct keys. |
| L1 | Clean and load, split correctly, fit regression and show validation MAE | **Pass.** Commit `f00db26` follows seal `9f4adf9`. [Missingness](../evidence/inspect.json), [fold processing](../estimator/train.py) and [baselines](../evidence/baseline.json). Pooled ridge MAE 7.8580 vs median 13.2431 across three expanding windows. |
| L2 | Engineer features with SQL windows, compare at least two models and tune the stronger one | **Pass.** `d06f216` and `d48944a`. [Window SQL](../warehouse/windows.sql), [calendar features](../estimator/features.py), [comparison table](evaluation.md) and [eight runs](../estimator/choice.json). Histogram 7.4645 vs LightGBM 7.4652. Three histogram variants tested. Best gain 0.0072 minute missed the [0.01 rule](selection.md). [Reserved confirmation](../evidence/confirm.json) MAE 7.3411. |
| L3 | Explain and ship with one-page operations advice, tested app, history tuning, partition and live-serving design | **Pass.** After selection, `02b43b0` froze the model, `3c247ce` locked predictions, `f53bccf` documented outcomes and `5cde6e1` added partition evidence. [Drivers](../evidence/confirm.json), [operations](operations.md), [API tests](../tests/test_api.py), [database](database.md), [live checks](serving.md). Launch locally with `python run.py`. |

## Page 2 · Data layer, metric and kickoff changes

| ID | Requirement | Status and evidence |
|---|---|---|
| 2A | Schema, constraints and wide-table rationale | **Pass.** [README](../README.md) and [DDL](../warehouse/schema.sql). An immutable quote avoids joins to mutable rider and restaurant profiles. Key, time, numeric, categorical and assignment checks reject invalid rows. |
| 2B | SQL features with explicit strictly prior frames | **Pass.** [Frames](../warehouse/windows.sql) cover zone 15 minutes and one hour and merchant seven days through one microsecond before acceptance. [SQL fixtures](../warehouse/checks.py) test ties, cold history, boundaries and future mutation. [Serving parity](../review/incremental.json) has zero mismatches on 136,000 quotes. |
| 2C | Index real access paths and show before/after plans on 500,000 rows | **Pass.** [Composite B-trees](../warehouse/indexes.sql) and [plans](../evidence/plans.json) for zone/time and merchant/time. Warm medians 17.474 → 0.061 ms and 15.895 → 0.033 ms. Identical results. |
| 2D | Report sealed MAE next to a naive baseline, leakage controls, understandable features and failure cases | **Pass.** [Independent judge](../evaluation/judge.py), [results](../evidence/judge.json), [protocol](protocol.md) and [error analysis](evaluation.md). Order-weighted MAE fell 48.00% vs median. See the ordinary and festival breakdown below. |
| 2E | Build and re-evaluate a festival slice with demand and traffic shift | **Pass.** [Predetermined dates](../protocol.json) and [slices](../evidence/score.json). 87,966 ordinary vs 48,034 festival orders. Daily volume rose from 4,189 to 6,862, gridlock from 21.56% to 52.83%, MAE from 7.3107 to 10.9287. One synthetic event limits generalization. |
| 2F | All tracks must adapt to a data-layer change without a rewrite | **Partial.** Implemented the new-query option through [zone pressure SQL](../warehouse/pressure.sql) at `f53bccf`. [Reader check and benchmark](../warehouse/pressure.py) compare 15 vs 45 minutes of demand, traffic coverage and missing prep. [Plans](../evidence/pressure.json) show 7.385 → 0.054 ms with the existing zone index and identical results. No more specific organizer instruction was located. Its acceptance remains open. |

## Page 3 · Common requirements

| ID | Requirement | Status and evidence |
|---|---|---|
| DB1 | Choose and justify storage against actual reads and writes | **Pass.** [README](../README.md) and [design](database.md) explain PostgreSQL bulk loading, historical windows, transactions and point lookups. |
| DB2 | Lean schema, keys and quality constraints | **Pass.** [Orders](../warehouse/schema.sql), [feed and singleton clock](../warehouse/serving.sql), [invalid-write checks](../warehouse/manage.py). No customer profile or speculative rider table. |
| DB3 | Measure every claimed index and partition with actual plans | **Pass.** [History](../evidence/plans.json), [pressure](../evidence/pressure.json), [serving branches](../review/incremental.json), [previous projection](../review/serving.json) and [monthly pruning](../evidence/partitions.json). Primary keys enforce integrity. No timing benefit is claimed for uniqueness or unused benchmark control indexes. |
| DB4 | Local one-command schema, seed, load and indexes | **Pass.** [Runner](../run.py) and [Compose](../compose.yaml). `python run.py verify` includes the disposable monthly partition experiment. |
| P1 | Robust inputs, missing data, failures, decision logs and parameterized queries | **Pass.** [API](../api.py), [zone](../warehouse/live_zone.sql), [merchant](../warehouse/live_merchant.sql), [ingestion](../warehouse/ingest.py) and [fault tests](../tests/test_api.py). Bound request values, null handling, warnings, 413/422/503, failed-session discard and decision logs. Dynamic benchmark identifiers come from fixed internal lists. |
| P2 | Configuration via environment, committed example, no credentials in history | **Pass within audit scope.** [Example](../.env.example), [exclusions](../.gitignore), generated local passwords in [setup](../run.py), [reader grants](../warehouse/reader.sql). Tracked paths and reachable Git blobs checked for common secrets. Pattern checks cannot prove absence of every possible secret. |
| P3 | Pinned dependencies and a single fresh-clone launch | **Pass.** [Exact Python pins](../requirements.txt), [image](../Dockerfile), [Compose](../compose.yaml) and [runbook](runbook.md). The host needs Python 3.10+, Git and Docker Compose v2. Initial downloads require network access. |
| P4 | Automated feature, split and API smoke tests in one command | **Pass.** [Features](../tests/test_features.py), [split](../tests/test_seal.py), [completion boundaries](../tests/test_time.py), [HTTP](../tests/test_api.py) and [live smoke](../smoke.py). `python run.py test` runs the isolated suite. `python run.py verify` includes the live service. |
| P5 | API reference, health and commit/model version | **Pass.** [Reference](api.md), [implementation](../api.py) and [live probes](../smoke.py). After setup use `/openapi.json`, `/health` and `/version`. The last returns the commit SHA and verified model SHA-256. |
| P6 | Root README and complete engineering documentation checked against code | **Pass.** See submission items S5 and S8. [Evidence tests](../tests/test_evidence.py) check required links, measured plans and recorded serving results. |
| D1 | Synthetic or licensed public data only, no real personal or company records | **Pass.** [Seeded simulation](../synth/generate.py) produces all model data. Seed 20261215 is recorded in [protocol.json](../protocol.json). Participant attribution is separate from the dataset. |
| D2 | Seal before modeling, commit script and seed, never tune on holdout | **Pass.** `9f4adf9` precedes the first fit. [Membership audit](../synth/audit.py), [selection rule](selection.md), [freeze](../evidence/freeze.json), [prediction receipt](../evidence/receipt.json) and [historical checks](../run.py). Earlier arrivals are usable, future outcomes are withheld. |
| D3 | DATA.md describes generation, fields, size, limits and split | **Pass.** [Data contract](../DATA.md) includes generated source, seed, units, date ranges, assumptions, biases, cold starts and pending labels. |
| D4 | Commit generation and loading scripts, keep large generated files out | **Pass.** [Generate](../synth/generate.py), [split](../synth/split.py), [load](../warehouse/manage.py), [ignore rules](../.gitignore). Raw and fitted files are recreated locally. The required predictions CSV stays in Git. |
| D5 | Document plausible relationships and messy observations | **Pass.** [Assumptions](../DATA.md), [development inspection](../evidence/inspect.json) and [limitations](limitations.md) cover preparation, congestion, workload, missing readings, outliers, completion-only sampling and simulated shift. Accuracy on a real fleet remains unknown. |

## Page 4 · Participation and evaluation

| ID | Rule | Status and evidence |
|---|---|---|
| R1 | Registration, fixed membership and original three-person rule | **Updated.** Coordinator now permits individual participation per the notice supplied by the participant. Team 40 has one participant, Anto Rishath A. The placement registration and original team list identify the participant. Acceptance of the corrected repository is separate. |
| R2 | Single track chosen by 10:15, no switching | **Partial.** Track B throughout Git history, including before 10:15 IST on 15 December. The support request also named Track B before 10:15. Formal track-lock records are external. |
| R3 | Individual account and genuine commits | **Pass.** [Ownership](../README.md) and Git history identify `Anto-Rishath008` throughout. Inspect with `git shortlog -sn HEAD` and `git log --reverse --oneline`. Repository permissions alone imply no authorship. |
| R4 | Direct and verify AI work, catch mistakes | **Pass.** [AI usage](../AI_USAGE.md) identifies OpenAI Codex, revisions, failed checks and fixes. |
| R5 | Understand, explain and debug owned work | **External.** [Architecture](architecture.md), [method](evaluation.md) and [trade-offs](database.md) support the individual interview. Personal understanding is assessed by the panel. |
| R6 | Public libraries or permitted APIs and own credentials | **Pass.** [Local estimators](../estimator/trees.py) and [dependencies](../requirements.txt). No hosted model or organizer credential needed. |
| R7 | Local open-source database | **Pass.** [PostgreSQL service](../compose.yaml) with no published database port. |
| R8 | Bring own data | **Pass.** See D1–D5. No organizer dataset dependency. |
| R9 | Preparation and build timing | **Open.** The dated virtual notice covered 14 December 18:00 to 15 December 18:00 IST and the allocation email invited work to start. Page 4 describes preparation the evening before and building on the day. Git records evening implementation starting 14 December at 22:50 IST. No explicit timing waiver has been verified. |
| R10 | Laptop, Python 3.10+, Git, AI tools and Docker or PostgreSQL | **Pass for tooling.** Local check used Python 3.12.2, Git 2.45.2, Compose 2.38.2 and Linux containers. See [setup](runbook.md). |
| R11 | No sharing between teams, collusion or copying | **External.** The repository has its own history, original synthetic pipeline and [AI disclosure](../AI_USAGE.md). Git cannot certify off-platform conduct, similarity review or mentor observations. |

The brief provides for repository review without a live demo. Mentoring, shortlisting and interview decisions belong to the organizers.

| Judging criterion | Weight | Evidence available to the judges |
|---|---:|---|
| Results and split integrity | 35% | **Covered.** [Committed predictions](../predictions.csv), [judge](../evidence/judge.json), [seed and dates](../protocol.json), [seal](../seal.json). Run `python run.py judge`. |
| Approach, ML and data reasoning | 25% | **Covered.** [Reasoning](../README.md), [generator assumptions](../DATA.md), [model comparisons](evaluation.md) and [storage rationale](database.md). |
| Evaluation and error analysis | 20% | **Covered.** [Errors and shift](evaluation.md), [operations recommendations](operations.md), [query plans](../evidence/plans.json), [serving measurements](serving.md) and [supplementary failure analysis](../reliability/README.md). |
| Code quality, documentation and reproducibility | 20% | **Covered.** [Runner](../run.py), [tests](../tests/test_evidence.py), [CI](../.github/workflows/check.yml), [runbook](runbook.md) and [limits](limitations.md). Hosted deployment is optional. |

## Page 5 · Submission

The repository is the complete deliverable. The named subject and repository are `40_FoodDeliveryTimePrediction`. The participant supplied `hr@valuehealthai.com` as the final recipient. A repository correction request is separate from submission. Any submission message should identify the participant and point to the repository. The code, predictions and evidence live in Git. No emailed code, external archive or local-only artifact is required.

| ID | Requirement | Status and evidence |
|---|---|---|
| S0 | Last eligible main commit before 18:00 IST and repository-only delivery | **Pass for repository contents and timing at audit.** Use `git log -1 --format="%H %cI" origin/main` after fetching. Internal target 17:00 IST on 15 December. Final receipt and judging are external. |
| S1 | Starter by 10:15, correct form link and public or reviewer access | **Partial.** GitHub creation was 14 December at 22:37 IST, before the stated cutoff. Independent repository with no starter lineage. Replacement requested from support at 10:13 and HR at 10:35 IST on 15 December. No confirmation located. Repository is private and an authorized reviewer account has not been identified. |
| S2 | Commits by every member using their own account throughout the day | **Pass for the individual entry.** See R1 and R3. The sole participant has commits across multiple event-day periods. |
| S3 | Template-format file with one estimate per test order | **Partial.** [CSV](../predictions.csv) has 136,000 unique IDs and positive six-decimal minutes. Header `order_id,predicted_delivery_minutes` matches the [committed contract](../protocol.json). [Independent alignment](../evaluation/contract.py) checks the full key set. No official template or exact header was located. |
| S4 | Generation, seed, split, schema, load, indexes and partition scripts in one command | **Pass.** `python run.py verify`. See DB4, D4, [index DDL](../warehouse/indexes.sql) and [partition DDL](../warehouse/partitions.sql). |
| S5 | Linked documentation in docs/ | **Pass.** [Architecture](architecture.md), [data model and plans](database.md), [API](api.md), [evaluation and errors](evaluation.md), [runbook](runbook.md), [limitations](limitations.md). |
| S6 | Production basics | **Pass.** P1–P6 cover pins, configuration, credentials, automated tests, health and version. |
| S7 | Hosted link if deployed | **Optional, omitted.** Local service only. See X4. |
| S8 | README approach, launch, development results, limits, schema and indexes, contributions | **Pass.** [README](../README.md) links the comparison, plans, documentation and the sole participant's responsibilities. |
| S9 | Name AI tools and give at least three concrete mistakes, detection and fixes | **Pass.** [AI usage](../AI_USAGE.md) includes cutoff ambiguity, ignored configuration, stale version, missing test mounts and a scenario type mismatch. |
| S10 | Data and split documentation | **Pass.** [DATA.md](../DATA.md), D1–D5 and the [seal](../seal.json). |

## Optional stretch items

| ID | Item | Status and evidence |
|---|---|---|
| X1 · p2 | Date partitioning, pruning, split and archive rationale | **Demonstrated.** [Five monthly ranges](../warehouse/partitions.sql), [festival query](../warehouse/festival.sql), [plans](../evidence/partitions.json) and [rationale](database.md). Matched counts on 636,000 rows. Only May scanned. Disposable benchmark, serving stays unpartitioned. |
| X2 · p2 | Materialized or TTL-backed live features with freshness and consistency trade-offs | **Implemented.** [Materialized base and transactional feed](../warehouse/serving.sql), [batch writer](../warehouse/ingest.py), [trade-offs](database.md) and [concurrency evidence](../review/performance.json). Live zone and merchant aggregates use this view. Rider workload is supplied at acceptance. |
| X3 · p3 | Dockerfile, app Compose service and push CI with lint and tests | **Implemented.** [Dockerfile](../Dockerfile), [Compose](../compose.yaml) and [Actions workflow](../.github/workflows/check.yml). |
| X4 · pp3,5 | Hosted URL with final version at README top | **Omitted.** No public deployment. Local launch and version remain available. |

## Organizer confirmations still needed

Confirm the recorded repository and route, reviewer access, independent starter exception, exact prediction format, any more specific database task and treatment of the timing conflict. The original allocation message printed 14 December 18:30. The dated virtual notice and Track B freeze support using 15 December 18:00 as the conservative final cutoff. No extension is assumed. This audit does not certify submission or approval.
