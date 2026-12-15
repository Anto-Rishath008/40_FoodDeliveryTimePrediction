"""Alternative quote representations, all computable as orders arrive."""
from data import FIELDS, WORK, Prior, dev, seconds
import numpy as np
import pandas as pd


def enriched(df):
    assert list(df) == FIELDS
    t = seconds(df)
    merchant = Prior(t, df.merchant_id.to_numpy())
    zone = Prior(t, df.zone.to_numpy())
    city = Prior(t, np.zeros_like(t))
    weather = df.weather.map(dict(dry=0, rain=1, storm=2)).to_numpy(float)
    traffic = df.traffic.map(dict(light=0, steady=1, heavy=2, gridlock=3)).to_numpy(float)
    prep = df.prep_minutes.to_numpy(float)
    active = df.active_orders.to_numpy(float)
    a = {"clock": (t % 86400) / 3600, "traffic_level": traffic, "weather_level": weather}
    merchant.window(56 * 86400)
    a["usual_long"] = mu = merchant.mean(prep)
    a["prep_diff"] = prep - mu
    a["prep_filled"] = np.where(np.isfinite(prep), prep, mu)
    a["prep_absent"] = np.isnan(prep).astype(float)
    a["distance_cycle"] = df.distance_km.to_numpy() * df.vehicle.eq("cycle").fillna(False).to_numpy(float)
    a["long_load"] = df.distance_km.to_numpy() * active
    a["long_traffic"] = df.distance_km.to_numpy() * traffic
    a["long_weather"] = df.distance_km.to_numpy() * weather
    # Fixed quarter-hours let the model distinguish the most recent observations
    # from trailing windows that can mix conditions across reporting boundaries.
    horizon = {"q": t % 900, "lastq": t % 900 + 900, "30": 1800, "90": 5400}
    for name, group in [("z", zone), ("c", city)]:
        for label, length in horizon.items():
            prefix = name + label + "_"
            a[prefix+"n"] = group.window(length)
            a[prefix+"active"] = group.mean(active)
            a[prefix+"traffic"] = group.mean(traffic)
            a[prefix+"weather"] = group.mean(weather)
            a[prefix+"prep"] = group.mean(prep - mu)
            a[prefix+"unassigned"] = group.mean(np.isnan(active).astype(float))
    # Relative demand factors account for zones of very different sizes.
    zn = zone.window(14 * 86400)
    cn = city.window(14 * 86400)
    a["zone_size"] = share = (zn + 100) / (cn + 1200)
    a["rate"] = (a["z30_n"] + 3) / (a["c30_n"] * share + 3)
    a["weather_filled"] = np.where(np.isnan(weather), a["zq_weather"], weather)
    a["traffic_filled"] = np.where(np.isnan(traffic), a["zlastq_traffic"], traffic)
    return pd.DataFrame(a, dtype=np.float32)


def context_design(name, base, extra=None):
    if extra is None:
        extra = pd.read_parquet(WORK / "extra.parquet")
    return pd.concat([base, extra], axis=1)


if __name__ == "__main__":
    from time import perf_counter
    df = dev()
    start = perf_counter()
    x = enriched(df[FIELDS])
    print(x.shape, "seconds", perf_counter()-start)
    x.to_parquet(WORK / "extra.parquet")
