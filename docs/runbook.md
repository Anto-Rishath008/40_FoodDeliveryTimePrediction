# Local deployment and reproduction

Use a full Git clone on a host with Python 3.10+, Git, Docker Engine with Linux containers and Compose v2. The host runs the standard-library controller only. The reference build used Linux amd64 containers on Docker Desktop with roughly 15 GiB available to the VM. Network access is needed for initial image and package downloads. Run commands from the repository root. No host PostgreSQL or Python packages are required.

| Command | Effect |
|---|---|
| `python run.py` | Build, run automated tests, regenerate and audit, recreate this checkout's order table, migrate, verify SQL parity, refit the fixed model, check digest, start API and run real HTTP probes |
| `python run.py test` | Build and run fast split, feature, fold, scorer and API tests without starting a database |
| `python run.py judge` | Regenerate the population and independently check the committed CSV against the eligible training median. No DB or refit |
| `python run.py evaluate` | Rebuild and compare the full scores without restarting the API. This stops the local API and replaces the checkout database table |
| `python run.py verify` | Full reproduction with database benchmarks, frozen refit, test replay, both scorers and live service probes |
| `python run.py research` | Also reproduce development inspection, baselines, feature comparison, fixed search and confirmation. Does not change the selected configuration |
| `python run.py api` | Restart the verified service after a commit when the DB and bundle already exist |
| `python run.py stop` | Stop this project's containers and retain its database volume and local files |

The runner uses a project name derived from the absolute checkout path. It creates random passwords in an ignored .env on first use. See [the example](../.env.example). Leave the file absent on first use or supply both password values privately. To move the API set ETA_PORT before launch, for example `$env:ETA_PORT='18040'` in PowerShell. The database has no published port. Keep the generated secrets with the corresponding volume. This service is for local review. Do not expose it without authentication, TLS, rate limits, monitoring and a live ingestion process.

**Rebuild behavior.** The full launch, verify, research and evaluate commands stop the API and replace the orders table in the checkout-specific database. Use only the dedicated Compose database. Benchmark jobs take table locks. Never run concurrent builds in one checkout. The runner never overwrites the checked-in predictions or original evidence. A failed transaction rolls back the table load. After migration failure rerun the full launch. The read role is re-granted during setup.

## Evidence to check

1. Verify the checkout is clean and has full ancestry with `git status --short --branch` and `git log --oneline`. A shallow archive cannot prove that the seal predates fits.
2. Compare .work/population/manifest.json with seal.json. The two held-out files have separate mount points. Keep the protected file off the training path.
3. Compare .work/models/refit.json with evidence/refit.json for the input, configuration and model digests. Runtime and memory need not agree. The service checks the model bytes on startup.
4. After verify, .work/predicted/receipt.json must match evidence/receipt.json. The scorer reads predictions.csv from Git. See .work/results/score.json and judge.json. Both paths must agree on counts, model MAE and median MAE. New index plans live under .work/export. The separate festival partition benchmark writes .work/features/partitions.json. Measured times vary.
5. Check /health and compare /version with `git rev-parse HEAD`. Run `python run.py api` after changing HEAD. A running container cannot discover a new commit by itself.

## If a step fails

- **Docker unreachable or build fails.** Start the Linux engine, check available memory and disk, and retry the pinned build. Do not substitute unpinned libraries. Docker logs and inspection output may contain local configuration. Redact secrets before sharing.
- **Seal, prediction or artifact mismatch.** Stop release. Check the full checkout, LF endings, architecture, versions and generated hashes. Never replace golden files to make a mismatch disappear. Use the independent judge path if only refitting fails.
- **Database login fails.** Check that the initial local .env is present and consistent with its own volume. An existing PostgreSQL cluster keeps its initial password. A separate clean clone uses an independent volume.
- **422 or 503.** Check [the request contract](api.md), UTC offset and assignment consistency for 422. For 503 inspect database readiness, role grants, service logs and the model digest. Use the full setup command to restore this disposable environment.
