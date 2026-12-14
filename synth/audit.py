"""Independent split audit. Read only key/time columns from snapshots, never late labels."""
import csv
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from split import ROOT, sha


def audit(folder):
    seal = json.loads((folder / "manifest.json").read_text())
    config = json.loads((ROOT / "protocol.json").read_text())
    cutoff = datetime.fromisoformat(seal["cutoff"])
    start = datetime.fromisoformat(config["day_zero_ist"]).replace(tzinfo=timezone(timedelta(hours=5, minutes=30)))
    assert cutoff == start + timedelta(days=config["dev_days"])
    seen = set()
    hashes = {name: hashlib.sha256() for name in ("ordinary", "festival")}
    prior = None
    for group in ("dev", "quotes"):
        path = folder / group / "orders.csv"
        assert sha(path) == seal["files"][group]["sha256"]
        with path.open(newline="") as file:
            rows = csv.reader(file)
            header = next(rows)
            assert header[:2] == ["order_id", "accepted_at"]
            assert ("delivery_minutes" in header) == (group == "dev")
            for count, (key, stamp, *_) in enumerate(rows, 1):
                key, stamp = int(key), datetime.fromisoformat(stamp)
                assert key not in seen and (prior is None or prior < (stamp, key))
                seen.add(key)
                prior = (stamp, key)
                assert (stamp < cutoff) == (group == "dev")
                if group == "quotes":
                    a, b = config["festival_half_open_days"]
                    name = "festival" if a <= (stamp - start).days < b else "ordinary"
                    hashes[name].update(key.to_bytes(8, "little"))
        assert count == seal["files"][group]["count"]
    assert count / len(seen) >= .15
    for group, digest in hashes.items():
        assert digest.hexdigest() == seal["slices"][group]["keys"]
    print(f"{len(seen)} unique chronological orders, {count / len(seen):.4%} held out")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    audit(Path(sys.argv[1]))
