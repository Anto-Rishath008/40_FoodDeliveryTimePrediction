"""Robust varying-coefficient regression with piecewise linear effects."""
import numpy as np
import pandas as pd


def features(name, b, a, p):
    d = b.distance_km - 5.
    w = a.weather_filled.fillna(.25)
    t = a.traffic_filled.fillna(1.5)
    u = b.active_orders.fillna(1)
    r = b.rating.fillna(4.45) - 4.45
    miss = b.active_orders.isna().astype(float)
    prep = a.prep_filled.fillna(18.) - 18.
    mu = a.usual_long.fillna(18.) - 18.
    load = (p.prev_fast-15.) / 10
    f = dict(dist=d, prep=prep, typical=mu, prep_miss=a.prep_absent,
             prep_fix=a.prep_absent * mu, assignment_miss=miss, orders=u, rating=r,
             rating_miss=b.rating.isna(), weekday=b.weekday, weekend=b.weekend,
             wet=w, storm=(w>1.5), traffic=t, gridlock=(t>2.5), light=(t<.5),
             cycle=b.vehicle_cycle, car=b.vehicle_car, weather_miss=a.weather_level.isna(),
             traffic_miss=a.traffic_level.isna(), hour=a.clock)
    for k in ("orders","wet","storm","traffic","gridlock","light","assignment_miss","rating",
              "weather_miss","traffic_miss","cycle","car"):
        f["dist_"+k] = d * f[k]
    for k in ("wet","traffic","cycle","car","orders"):
        f["orders_"+k] = u * f[k]
    for k in ("cycle","car","wet"):
        f["traffic_"+k] = t * f[k]
        f["travel_"+k] = t * d * f[k]
    for k in ("cycle","car"):
        f["rain_"+k] = d * w * f[k]
    for key, values, knots in [("dist",d,[-2,1,6]), ("prep",prep,[-7,0,7]),
                               ("rating",r,[-.35,0,.35]), ("hour",a.clock,[8,11,13,16,18,20,23])]:
        for knot in knots:
            f[f"{key}_{knot}"] = np.maximum(0, values-knot)
    if name == "spline_raw":
        return pd.DataFrame(f, dtype=np.float32)
    if name == "spline_relative":
        return relative_features(f, b, a, p)
    for k in ("zq_traffic","zq_active","zq_prep","zq_unassigned","z30_traffic","z30_active",
              "z30_prep","c30_n","c30_traffic","cq_weather","zone_size","rate"):
        f[k] = a[k].fillna(0.)
    f["zone_obs"] = (a.zq_n > 0)
    f["traffic_sub"] = (a.zq_traffic.fillna(1.5) - 1.5) * f["traffic_miss"]
    f["weather_sub"] = (a.cq_weather.fillna(.25) - .25) * a.weather_filled.isna()
    f["missing_rider"] = miss * a.zq_active.fillna(.8)
    for i in range(1, 9):
        f[f"lag_{i}"] = p[f"n15_{i}"]
    for k in ("orders","assignment_miss","prep_miss","dist","traffic","gridlock","wet"):
        f["load_"+k] = load * f[k]
    for k, v in [("fast",p.prev_fast),("slow",p.prev_slow),("recent",p.n15_1)]:
        for i, knot in enumerate({"fast":[6,12,18,24,32], "slow":[12,24,36,48,60],
                                  "recent":[4,8,12,16,20]}[k]):
            f[k+str(i)] = np.maximum(0, v-knot)
    for key in b:
        if key.startswith("zone_"):
            f[key] = b[key]
            f[key+"_load"] = b[key] * load
    return pd.DataFrame(f, dtype=np.float32)


def relative_features(f, b, a, p):
    # A fixed count can imply very different capacity pressure across zones.
    # Use a strictly historical share with restrained shrinkage at cold start.
    share = a.zone_size.clip(.035,.16) * 12
    fast = p.prev_fast / share
    slow = p.prev_slow / share
    z = (fast - 15.) / 10
    f["volume"] = z
    f["long_volume"] = (slow-30.) / 20
    f["zone_share"] = share
    f["relative_demand"] = a.rate
    for k, v, knots in [("rapid",fast,[4,8,12,16,20,25,32,40]),
                        ("slow",slow,[10,20,30,40,50,60]),
                        ("recent",p.n15_1/share,[3,6,9,12,16,20]),
                        ("prep_low",f["prep"],[-13,-11,-9])]:
        for knot in knots:
            f[k+str(knot)] = np.maximum(0, v-knot)
    # Shrink noisy short windows toward the rolling aggregate.
    w = a.zq_n / (a.zq_n+3)
    for col, default in [("traffic",1.5), ("active",.8), ("prep",0.), ("unassigned",.09)]:
        prior = a["z30_"+col].fillna(default)
        recent = a["zq_"+col].fillna(prior)
        f["prior_"+col] = prior
        f["now_"+col] = w*recent + (1-w)*prior
    f["city_weather"] = a.cq_weather.fillna(.25)
    f["missing_weather"] = (f["city_weather"] - .25) * a.weather_filled.isna()
    f["missing_traffic"] = (f["now_traffic"] - 1.5) * f["traffic_miss"]
    for k in ("now_traffic","prior_traffic","missing_weather","missing_traffic","now_active"):
        f[k+"_dist"] = f[k] * f["dist"]
    for k in ("dist","assignment_miss","prep_miss","orders","traffic","gridlock","wet","cycle","car",
              "now_traffic","now_active","traffic_miss","prep","weekend"):
        f[k+"_demand"] = f[k] * z
        if k in ("dist","assignment_miss","prep_miss","orders","traffic","gridlock","wet"):
            f[k+"_peak"] = f[k] * np.maximum(0,z)
            f[k+"_slow"] = f[k] * f["long_volume"]
    for k in ("now_traffic","prior_traffic","now_active","prior_active","wet","traffic","dist"):
        f["assignment_"+k] = f["assignment_miss"] * f[k]
    for i in range(1,9):
        f[f"lag_{i}"] = p[f"n15_{i}"] / share
    for key in b:
        if key.startswith("zone_"):
            f[key] = b[key]
            f[key+"_speed"] = b[key] * f["dist"]
            f[key+"_load"] = b[key] * z
            f[key+"_peak"] = b[key] * np.maximum(0,z)
    return pd.DataFrame(f, dtype=np.float32)


class Robust:
    """Solve smoothed absolute error with a ridge penalty by iterated weighted LS."""
    def __init__(self, name):
        self.name = name

    def fit(self, x, y):
        values = x.to_numpy(dtype=np.float64)
        self.center = values.mean(0)
        self.scale = values.std(0).clip(.03)
        z = (values-self.center)/self.scale
        z = np.ascontiguousarray(np.column_stack((np.ones(len(y)), z)))
        ridge = np.eye(z.shape[1]) * 60
        ridge[0,0] = 0
        w = np.ones(len(y))
        for delta in (10,6,4,3,2,2,2,2):
            zw = z * np.sqrt(w)[:,None]
            beta = np.linalg.solve(zw.T @ zw + ridge, z.T @ (w*y))
            w = delta / np.hypot(delta, z @ beta - y)
        self.coef = beta[1:] / self.scale
        self.intercept = float(beta[0] - self.center @ self.coef)
        return self

    def predict(self, x):
        return np.asarray(x) @ self.coef + self.intercept
