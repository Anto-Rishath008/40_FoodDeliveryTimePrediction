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
