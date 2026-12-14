"""Generate once per run, separating protected truths from quote snapshots."""
import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from generate import generate, IST

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ["synth/generate.py", "synth/split.py", "protocol.json", "docs/protocol.md", "requirements.txt"]


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def partition(frame, cfg):
    start = pd.Timestamp(cfg["day_zero_ist"], tz=IST)
    days = (frame.accepted_at - start).dt.days
    test = days >= cfg["dev_days"]
    a, b = cfg["festival_half_open_days"]
    festival = days.between(a, b - 1)
    dev, late = frame[~test], frame[test]
    valid = (
        frame.order_id.is_unique and frame.order_id.notna().all()
        and frame.accepted_at.is_monotonic_increasing
        and days.between(0, cfg["end_day"] - 1).all()
        and frame.delivery_minutes.between(.01, 9999).all()
        and len(dev) == cfg["dev_orders"] and len(late) == cfg["test_orders"]
        and test.mean() >= .15 and 0 < festival.sum() < len(late)
        and not (festival & ~test).any() and dev.accepted_at.max() < late.accepted_at.min()
    )
    if not valid:
        raise ValueError("Invalid population, split or chronology")
    return dev, late.drop(columns="delivery_minutes"), late[["order_id", "delivery_minutes"]], festival[test]


def build(folder):
    cfg = json.loads((ROOT / "protocol.json").read_text())
    dev, quotes, truth, festival = partition(generate(cfg), cfg)
    manifest = {"seed": cfg["seed"], "source": {p: sha(ROOT / p) for p in CONTRACT},
                "cutoff": (pd.Timestamp(cfg["day_zero_ist"], tz=IST)
                           + pd.Timedelta(days=cfg["dev_days"])).isoformat(),
                "files": {}, "slices": {}}
    for name, data in [("dev", dev), ("quotes", quotes), ("protected", truth)]:
        path = folder / name / "orders.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        data.to_csv(path, index=False, lineterminator="\n", date_format="%Y-%m-%dT%H:%M:%SZ",
                    float_format="%.2f", na_rep="")
        info = {"count": len(data), "sha256": sha(path)}
        if name != "protected":
            info.update(first=data.accepted_at.min().isoformat(), last=data.accepted_at.max().isoformat())
        manifest["files"][name] = info
    for name, mask in [("ordinary", ~festival), ("festival", festival)]:
        ids = quotes.order_id[mask].to_numpy(dtype="<i8")
        manifest["slices"][name] = {"count": len(ids), "keys": hashlib.sha256(ids.tobytes()).hexdigest()}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", newline="\n")
    if (ROOT / "seal.json").exists() and manifest != json.loads((ROOT / "seal.json").read_text()):
        raise RuntimeError("Seal drift. Refusing this generation")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    build(parser.parse_args().folder)
