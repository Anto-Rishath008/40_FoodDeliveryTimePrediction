"""The only downstream job given protected outcomes. Never fits or writes predictions."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

from contract import align, CFG, COMPARATORS, digest, ETA, ID, SEAL, snapshots


def summarize(block):
    y = block.delivery_minutes
    error = block[ETA] - y
    absolute = error.abs()
    mae = float(absolute.mean())
    reference = {k: float((block[k] - y).abs().mean()) for k in COMPARATORS}
    days = block.day.nunique()
    return dict(n=len(block), days=int(days), orders_per_day=len(block) / days,
                actual_mean=float(y.mean()), mae=mae, signed=float(error.mean()),
                p90_absolute=float(absolute.quantile(.90)), under_by_over_10=float((error < -10).mean()),
                gridlock=float((block.traffic.fillna("") == "gridlock").mean()),
                **reference, gain_minutes={k: v - mae for k, v in reference.items()},
                gain_pct={k: 100 * (1 - mae / v) for k, v in reference.items()})


def daily_sensitivity(days):
    # Paired resampling by complete date. Treat as descriptive for one festival.
    rng = np.random.default_rng(CFG["bootstrap_seed"])
    stats = pd.DataFrame(days.values())
    samples = rng.integers(0, len(stats), (2000, len(stats)))
    weights = stats.n.to_numpy()[samples]
    result = {}
    for name in ("median", "ridge"):
        gains = (stats[name] - stats.mae).to_numpy()
        averages = (weights * gains[samples]).sum(axis=1) / weights.sum(axis=1)
        result[name] = dict(days_won=int((gains > 0).sum()), days=len(days),
                            paired_day_resampling_p025_p975=np.quantile(averages, [.025, .975]).tolist())
    return result


def score():
    frame, festival = snapshots()
    receipt = json.loads(Path("evidence/receipt.json").read_text())
    paths = {"predictions.csv": "predictions.csv", "baselines.csv": "/predicted/baselines.csv",
             "replay": "/features/replay.csv"}
    if any(digest(path) != receipt[name] for name, path in paths.items()):
        raise ValueError("Frozen predictions or replay mismatch")
    frame[ETA] = align(pd.read_csv(paths["predictions.csv"]), frame[ID], [ETA])[ETA]
    frame[COMPARATORS] = align(pd.read_csv(paths["baselines.csv"]), frame[ID], COMPARATORS)[COMPARATORS]
    truth = "/protected/orders.csv"
    if digest(truth) != SEAL["files"]["protected"]["sha256"]:
        raise ValueError("Outcome digest mismatch")
    frame["delivery_minutes"] = align(pd.read_csv(truth), frame[ID], ["delivery_minutes"]).delivery_minutes
    frame["day"] = frame.accepted_at.dt.strftime("%Y-%m-%d")
    days = {str(k): summarize(rows) for k, rows in frame.groupby("day")}
    result = dict(overall=summarize(frame), ordinary=summarize(frame[~festival]),
                  festival=summarize(frame[festival]), daily=days, paired=daily_sensitivity(days))
    hour = frame.accepted_at.dt.hour
    masks = {"peak": hour.isin([12, 13, 14, 18, 19, 20, 21]),
             "long_trip": frame.distance_km >= 8, "loaded": frame.active_orders >= 2,
             "cold_merchant": frame.merchant_volume == 0, "missing_prep": frame.prep_minutes.isna(),
             "missing_any": frame[["weather", "traffic", "prep_minutes", "rating", "active_orders",
                                   "vehicle"]].isna().any(axis=1),
             "storm": frame.weather == "storm", "gridlock": frame.traffic == "gridlock"}
    masks.update({f"zone_{z}": frame.zone == z for z in range(12)})
    result["slices"] = {k: summarize(frame[v]) if v.any() else {"n": 0} for k, v in masks.items()}
    weekday = frame.accepted_at.dt.weekday
    result["weekday_matched_shift"] = {
        str(i): summarize(frame[(weekday == i) & festival])["mae"]
        - summarize(frame[(weekday == i) & ~festival])["mae"] for i in range(7)
    }
    for k in ("overall", "ordinary", "festival", "paired"):
        print(k, result[k])
    Path("/results/score.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    score()
