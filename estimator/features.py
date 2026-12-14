"""Only observations available at quote time. Shared by batch and online inference."""
import pandas as pd

NUM = ["distance_km", "prep_minutes", "rating", "active_orders"]
CAT = ["weather", "traffic", "vehicle", "zone", "hour", "weekday"]


def raw(frame):
    out = frame[NUM + CAT[:4]].copy()
    local = pd.to_datetime(frame.accepted_at, utc=True).dt.tz_convert("Asia/Kolkata")
    out["hour"] = local.dt.hour
    out["weekday"] = local.dt.dayofweek
    for col in CAT:
        out[col] = out[col].astype("string").fillna("missing").astype(str)
    return out


HISTORY = ["arrivals_15", "arrivals_60", "recent_prep", "busy_share", "usual_prep", "merchant_volume"]
DOMAINS = {"weather": ["dry", "rain", "storm"], "traffic": ["light", "steady", "heavy", "gridlock"],
           "vehicle": ["cycle", "motorbike", "car"]}


def matrix(frame, mode="all"):
    data = raw(frame)
    # Closed domains, no data-dependent category vocabulary. Unknowns use missing.
    out = data[NUM].astype(float).copy()
    for col, values in DOMAINS.items():
        for value in values:
            out[f"{col}_{value}"] = (data[col] == value).astype(float)
    for z in range(12):
        out[f"zone_{z}"] = (data.zone == str(z)).astype(float)
    out["hour"] = data.hour.astype(int)
    out["weekday"] = data.weekday.astype(int)
    if mode != "raw":
        out["weekend"] = (out.weekday >= 5).astype(int)
        out["peak"] = out.hour.isin([12, 13, 14, 18, 19, 20, 21]).astype(int)
    if mode in ("zone", "all"):
        for col in HISTORY[:4 if mode == "zone" else 6]:
            out[col] = frame[col].astype(float)
    return out
