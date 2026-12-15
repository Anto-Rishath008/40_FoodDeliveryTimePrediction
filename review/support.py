"""Check observed ranges on exactly the frozen, label-eligible development rows."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("distance_km", "prep_minutes", "rating", "active_orders", "arrivals_15", "arrivals_60",
          "recent_prep", "busy_share", "usual_prep", "merchant_volume")


def observed_ranges(rows):
    limits = {key: [float("inf"), float("-inf")] for key in FIELDS}
    count = 0
    for row in rows:
        # Export masks orders still pending at the fit cutoff. Never use duration values.
        if not row["delivery_minutes"]:
            continue
        count += 1
        for key, pair in limits.items():
            if row[key]:
                value = float(row[key])
                if value < pair[0]:
                    pair[0] = value
                if value > pair[1]:
                    pair[1] = value
    return {"eligible_rows": count, "limits": limits}


def calculate():
    refit = json.loads((ROOT / "evidence/refit.json").read_text())
    source = ROOT / ".work/export/train/orders.csv"
    if hashlib.sha256(source.read_bytes()).hexdigest() != refit["input_sha256"]:
        raise ValueError("Need the original final development export")
    with source.open(newline="") as stream:
        profile = observed_ranges(csv.DictReader(stream))
    if profile["eligible_rows"] != refit["counts"]["train"]:
        raise ValueError("Unexpected development eligibility")
    return {**profile, "input_sha256": refit["input_sha256"]}


if __name__ == "__main__":
    result = calculate()
    if result != json.loads(Path(__file__).with_suffix(".json").read_text()):
        raise SystemExit("Development limits changed")
    print("Verified fit ranges", json.dumps(result, allow_nan=False))
