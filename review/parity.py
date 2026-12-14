"""Black-box estimate comparison. Uses quoted inputs and committed predictions only."""
import csv
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

IST = timezone(timedelta(hours=5, minutes=30))
ROOT = Path(__file__).resolve().parents[1]


def samples():
    path = ROOT / ".work/population/quotes/orders.csv"
    seal = json.loads((ROOT / "seal.json").read_text())
    if hashlib.sha256(path.read_bytes()).hexdigest() != seal["files"]["quotes"]["sha256"]:
        raise ValueError("Quote digest mismatch")
    seen = set()
    with path.open(newline="") as stream:
        for row in csv.DictReader(stream):
            at = datetime.fromisoformat(row["accepted_at"].replace("Z", "+00:00")).astimezone(IST)
            block = (at.date(), at.hour // 6)
            if block in seen:
                continue
            seen.add(block)
            key = row.pop("order_id")
            for field in ("merchant_id", "zone", "active_orders", "rating", "distance_km", "prep_minutes"):
                row[field] = json.loads(row[field] or "null")
            yield key, {k: v if v != "" else None for k, v in row.items()}


def compare(base, commit):
    with urlopen(base + "/version", timeout=10) as response:
        version = json.load(response)
    if (version["commit_sha"] != commit or version["model_version"] !=
            json.loads((ROOT / "evidence/refit.json").read_text())["sha256"]):
        raise RuntimeError("Wrong running release")
    with (ROOT / "predictions.csv").open(newline="") as stream:
        expected = {r["order_id"]: r["predicted_delivery_minutes"] for r in csv.DictReader(stream)}
    checked = matched = 0
    for key, quote in samples():
        request = Request(base + "/predict", data=json.dumps(quote).encode(),
                          headers={"Content-Type": "application/json"})
        with urlopen(request, timeout=10) as response:
            result = json.load(response)
        if result["model_version"] != version["model_version"]:
            raise RuntimeError("Model changed during verification")
        checked += 1
        matched += f'{result["predicted_delivery_minutes"]:.6f}' == expected[key]
    print(f"HTTP {commit[:7]}: {matched}/{checked} match the submitted minutes to six decimals")
    return checked, matched
