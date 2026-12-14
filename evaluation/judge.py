"""Fast independent scoring path, without an estimator, refit, pickle or SQL server."""
import json
from pathlib import Path

import pandas as pd

from contract import align, CFG, digest, ETA, ID, SEAL


def read_group(name, columns):
    path = f"/population/{name}/orders.csv"
    if digest(path) != SEAL["files"][name]["sha256"]:
        raise ValueError(f"Changed {name} population")
    return pd.read_csv(path, usecols=columns)


def judge():
    receipt = json.loads(Path("evidence/receipt.json").read_text())
    if digest("predictions.csv") != receipt["predictions.csv"]:
        raise ValueError("Unverified predictions")
    dev = read_group("dev", ["accepted_at", "delivery_minutes"])
    completed = pd.to_datetime(dev.accepted_at, utc=True) + pd.to_timedelta(
        (dev.delivery_minutes * 60000).round(), unit="ms")
    naive = dev.delivery_minutes[completed < pd.Timestamp(SEAL["cutoff"])].median()
    quotes = read_group("quotes", [ID, "accepted_at"])
    pred = align(pd.read_csv("predictions.csv"), quotes[ID], [ETA])[ETA]
    truth = align(read_group("protected", [ID, "delivery_minutes"]), quotes[ID],
                  ["delivery_minutes"]).delivery_minutes
    day = (pd.to_datetime(quotes.accepted_at, utc=True)
           - pd.Timestamp(CFG["day_zero_ist"], tz="Asia/Kolkata")).dt.days
    a, b = CFG["festival_half_open_days"]
    festival = day.between(a, b - 1)
    out = {}
    for name, mask in [("overall", day >= CFG["dev_days"]), ("ordinary", ~festival), ("festival", festival)]:
        out[name] = dict(n=int(mask.sum()), median=float((truth[mask] - naive).abs().mean()),
                         mae=float((truth[mask] - pred[mask]).abs().mean()))
    print(json.dumps(out, indent=2))
    Path("/results/judge.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    judge()
