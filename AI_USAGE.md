# AI assistance and accountability

OpenAI Codex generated and ran the implementation, experiments, tests and documentation under the participant's direction. Separate Codex workstreams reviewed the split and release paths and implemented the API with tests. Anto Rishath A (GitHub account `Anto-Rishath008`) is the only participant and owns the entire submission. The coordinator update permitting individual participation was supplied by the participant. All automated work is attributed to Codex. No separate human contributor or independent human review is claimed.

## Corrections with evidence

| Issue in agent work | How it was found | What changed and how it was checked |
|---|---|---|
| My initial evaluation plan left the day-98 decision time ambiguous. That would allow validation to use outcomes unavailable when confirmation began. | A separate protocol review asked which midnight made a label eligible. | The committed protocol fixes each boundary in IST. SQL masks later labels and Python checks strict completion before each origin. [A test](tests/test_time.py) puts completions exactly at both boundaries. The [first three validations](evidence/baseline.json) exclude 90 pending labels. |
| An earlier local exclusion pattern hid the configuration example along with private environment files. | A preparation check with git check-ignore traced the match to the local exclude file. | Added the explicit exception for .env.example, kept .env ignored, verified the example is tracked and checked the clean clone. See [.gitignore](.gitignore). |
| I first used the legacy HTTP client in the preparation environment. | Starlette emitted a deprecation warning from its TestClient fallback. | Switched to the compatible pinned httpx2 stack. The [API tests](tests/test_api.py) run under Python warnings-as-errors in Compose. |
| I started the first local API probe from a working tree that still had uncommitted service files. | Comparing /version with Git showed an older SHA that did not yet contain api.py. | The release launcher now requires committed service inputs and verifies the bundle. After committing, I recreated the service and checked /version and the live quote with [the smoke probe](smoke.py). A separate clone served its own SHA. |
| I added repository evidence tests without mounting their evidence in the isolated test service. | The host check passed, then the Docker suite reported FileNotFoundError for evidence/score.json. The link scan also lacked the root documents. | Mounted only the tracked reports, documents, predictions and linked sources read-only in the test service. Added explicit document presence checks and reran the suite. Fit mounts remain unchanged. |

The first three incidents were caught during preparation or protocol design. The last two occurred during integration.

A final read-only review found that the host runner promised Python 3.10 but used the newer hashlib.file_digest. I replaced the host call with a streaming SHA-256 and verified the seal, bundle and predictions on Python 3.10.19. Container code uses its pinned Python 3.12 runtime. Model trials are recorded separately in [the evaluation](docs/evaluation.md). A rejected candidate is an experimental outcome, not an AI mistake.

## Post-score review

Codex also probed valid but extreme inputs using the example quote. The same ETA appeared at 32 km and 100 km without a warning. The added diagnostic uses observed ranges from the original fit export. Tests check both boundaries, missing readings and that the estimator still receives the unmodified inputs.

Codex also performed the independent engineering review, wrote the serving projection, local UI and checks, and updated the documentation. The earlier API had passed a small development sample while omitting subsequent arrivals available to the batch replay. The fixed time-based HTTP sample exposed 107 differences in 112 estimates. The replacement matched all 112. During integration the agent passed a directory to a guard expecting files. The service refused to launch. The guard now checks the four UI files individually. Browser checks covered desktop and mobile, edited inputs and all three examples. No new predictions replaced the submission. These automated checks do not imply independent human verification or additional team authors.

## Supplementary research

Codex implemented the additional synthetic comparison and separately replayed the selected recipes under the participant's direction. During the SQL check the first adapter combined a local hour with UTC minutes. Comparing all feature columns exposed the half-hour discrepancy. After converting the entire timestamp to Asia/Kolkata, a fresh check on 136,000 quotes passed. The single-order benchmark included feature construction and showed why the prepared-vector timing alone was insufficient for a release decision. See the [research appendix](docs/research/README.md). The audit describes automated verification, without a separate human reviewer.

## Reliability and serving release

Codex preregistered the [reliability comparison](reliability/PROTOCOL.md), ran the isolated stages and their replay, implemented the incremental service, and measured the [acceptance checks](review/acceptance.md). The first split adapter expected three return values. Its strict check failed before fitting. Discarding the unused fourth metadata object preserved all three serialized files from the first trial. The outcome was reported despite failure of the practical improvement, interval and risk criteria.

A mock scenario test accepted a workload of 1.0 because it compared equal to 1 in Python. The live smoke probe submitted the scenario back to the strict API and received 422. The response now preserves integers. Unit tests verify the type and the real smoke test replays every scenario on all three examples. The first concurrency probe also assumed that the writer status was the last line of buffered output. It now matches the explicit status line and checks both statuses and the observed database states. The live probe used a disposable database. These are automated checks by the same assistant.
