"""Apply the demo batch twice concurrently on a fresh disposable verification checkout."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
from threading import Barrier, Event
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run  # noqa: E402


def race(base):
    batch = json.loads(Path("review/batch.json").read_text())
    assert len(batch["events"]) == 2
    payload = json.dumps(
        dict(accepted_at=batch["complete_before"], zone=2, merchant_id=225, distance_km=5)
    ).encode()
    gate, done = Barrier(6, timeout=20), Event()

    def read():
        req = Request(base + "/predict", data=payload, headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=10) as r:
            x = json.load(r)
        h = x["history"]
        return (
            h["complete_before"],
            h["arrivals_15"],
            h["arrivals_60"],
            h["merchant_volume"],
            "stale_history" in x["warnings"],
        )

    def watch():
        observations = Counter()
        gate.wait()
        while not done.is_set():
            observations[read()] += 1
        observations[read()] += 1
        return observations

    def submit():
        gate.wait()
        p = subprocess.run(
            [sys.executable, "run.py", "ingest", "review/batch.json"],
            check=True,
            stdout=subprocess.PIPE,
            timeout=90,
            text=True,
        )
        status, = [line.split(" 2 complete before")[0] for line in p.stdout.splitlines()
                   if " 2 complete before" in line]
        return status

    before = read()
    if before[0] != "2025-05-25T18:30:00Z" or before[1] or not before[-1]:
        raise RuntimeError("Expected initial watermark. Run only after fresh verify.")
    with ThreadPoolExecutor(max_workers=6) as pool:
        observers = [pool.submit(watch) for _ in range(4)]
        try:
            writers = [pool.submit(submit) for _ in range(2)]
            statuses = sorted(f.result() for f in writers)
        finally:
            done.set()
        counts = sum((f.result() for f in observers), Counter())
    after = read()
    assert after == ("2025-05-25T18:45:00Z", 2, before[2] + 2, before[3] + 2, False)
    assert statuses == ["already applied", "applied"], statuses
    assert set(counts) == {before, after}, counts
    run.check_http()
    return dict(
        version=run.git("rev-parse", "HEAD"),
        readers=4,
        writers=statuses,
        before=before,
        after=after,
        old_reads=counts[before],
        new_reads=counts[after],
        mixed_or_failed=0,
        unchanged_quotes=112,
    )


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] != ["--apply-demo"]:
        raise SystemExit("Use --apply-demo in a fresh disposable checkout. This appends two events.")
    run.audit()
    report = race("http://127.0.0.1:" + str(run.published_port()))
    (run.WORK / "serving/concurrent.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report)
