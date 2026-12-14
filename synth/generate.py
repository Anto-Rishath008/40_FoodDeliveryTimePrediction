"""Fictional city. All dynamics and units here are assumptions, not fitted estimates."""
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

IST = timezone(timedelta(hours=5, minutes=30))
ZONES = 12
SLOTS = 96  # 15-minute demand cells per day


def persistent(rng, shape, memory):
    x = rng.normal(size=shape)
    for i in range(1, len(x)):
        x[i] = memory * x[i - 1] + np.sqrt(1 - memory**2) * x[i]
    return x


def carry(x, decay):
    """Earlier cells only. Geometrically decaying work from previous arrivals."""
    y = np.zeros_like(x, dtype=float)
    for i in range(1, len(x)):
        y[i] = decay * y[i - 1] + (1 - decay) * x[i - 1]
    return y


def generate(cfg):
    rngs = np.random.SeedSequence(cfg["seed"]).spawn(6)
    city, arrivals, skies, roads, sensors, service = map(np.random.default_rng, rngs)
    days = cfg["end_day"]
    cells = days * SLOTS
    day = np.arange(cells)[:, None] // SLOTS
    hour = (np.arange(cells)[:, None] % SLOTS + .5) / 4
    weekend = (day % 7 >= 5).astype(float)
    left, right = cfg["festival_half_open_days"]
    festival = (day >= left) & (day < right)
    size = city.uniform(.62, 1.45, ZONES)
    central = city.uniform(0, 1, ZONES)
    rain = persistent(skies, (cells, 1), .97) + .42 * persistent(skies, (cells, ZONES), .87)
    weather = np.digitize(rain, [.78, 1.64])
    surge = persistent(arrivals, (cells, ZONES), .90)

    def peak(mid, spread):
        return np.exp(-.5 * ((hour - mid) / spread) ** 2)

    meals = (.025 + .45 * peak(8.5, 1.1) + (1.25 + central) * peak(13 + .6 * weekend, 1.38)
             + (1.85 + .6 * weekend) * peak(19.7 + .6 * festival, 1.55)
             + .27 * peak(16, 3.5))
    exposure = (size * meals * np.exp(.31 * surge + .08 * weather)
                * city.lognormal(0, .11, (days, 1))[day[:, 0]]
                * (1 + festival * (.25 + 1.85 * central * peak(21, 2.6))))
    # Condition each period on its declared volume. Preserve the weather and queue state.
    split = cfg["dev_days"] * SLOTS
    volumes = []
    for weights, n in [(exposure[:split], cfg["dev_orders"]), (exposure[split:], cfg["test_orders"])]:
        volumes.append(arrivals.multinomial(n, (weights / weights.sum()).ravel()))
    counts = np.concatenate(volumes).reshape(cells, ZONES)
    # Workforce scales with usual market size. Surges can exceed local capacity.
    backlog = carry(counts / size, .65)
    pressure = np.maximum(0, backlog - 3.0)
    road_noise = persistent(roads, counts.shape, .94)
    road = (.32 + .28 * central + .54 * peak(9, 1.4) + .49 * peak(18, 2.2)
            + .24 * weather + .088 * pressure + .20 * road_noise
            + festival * central * peak(20.5, 2.7) * .63)
    slot, zone = np.divmod(np.repeat(np.arange(counts.size), counts.ravel()), ZONES)
    n = len(zone)
    second = slot * 900 + arrivals.integers(0, 900, n)
    start = int(datetime.fromisoformat(cfg["day_zero_ist"]).replace(tzinfo=IST).timestamp())
    local = second // 86400
    busy = pressure[slot, zone]
    wet = weather[slot, zone]
    # Local merchants and couriers, including later entrants. Ratings reflect experience
    # imperfectly. The provisional dispatch snapshot can be stale or absent.
    merchant = zone * 100 + city.integers(0, 76 + local // 7, n)
    rider = zone * 500 + city.integers(0, 350 + local, n)
    menu = city.uniform(7, 25, ZONES * 100)[merchant]
    skill = city.normal(size=ZONES * 500)[rider]
    vehicle = city.choice(3, ZONES * 500, p=[.16, .71, .13])[rider]
    distance = np.clip(city.gamma(2.1, 1.8, n) + .4 + (1 - central[zone]) * 1.5, .3, 32)
    load = np.minimum(4, city.poisson(.30 + .12 * busy + .12 * wet))
    quote = np.maximum(4, menu + city.normal(0, 3, n) + .52 * busy)
    # Preparation and rider approach overlap. Disruptions, route winding and
    # real queue clearance are deliberately unobserved at order acceptance.
    kitchen = np.maximum(2, quote + .57 * busy + service.normal(0, 2 + .18 * menu + .32 * busy))
    approach = (4 + 2.6 * load + .9 * busy + wet) * service.lognormal(-.10, .48, n)
    handoff = service.gamma(2, 1.2, n)
    congestion = np.maximum(.1, road[slot, zone] + service.normal(0, .16, n))
    pace = np.choose(vehicle, [3.35, 1.86, 2.04])
    detour = service.gamma(1.8, 2.2, n) * load
    travel = distance * (pace + 1.07 * congestion + .27 * wet) * service.lognormal(-.02, .22, n)
    access = service.gamma(2, 1.55, n)
    incident = (service.random(n) < .018 + .009 * wet) * service.gamma(2, 10, n)
    minutes = np.maximum(3, np.maximum(kitchen, approach) + handoff + detour + travel
                         + access + incident - .95 * skill)
    lag = sensors.random(n) < np.minimum(.6, .06 + .035 * busy)
    observed = road[np.maximum(slot - lag, 0), zone] + sensors.normal(0, .16, n)
    traffic = np.digitize(observed, [.61, 1., 1.45])
    unknown = sensors.random(n) < np.minimum(.45, .035 + .012 * busy + .017 * wet)

    def nullable(values, mask):
        return pd.Series(values).mask(mask)

    frame = pd.DataFrame({
        "order_id": arrivals.permutation(n) + 10000000,
        "accepted_at": pd.to_datetime(start + second, unit="s", utc=True),
        "zone": zone,
        "merchant_id": merchant,
        "distance_km": distance.round(2),
        "prep_minutes": nullable(quote.round(1), sensors.random(n) < .025 + .005 * busy),
        "weather": nullable(np.array(["dry", "rain", "storm"])[wet], sensors.random(n) < .018),
        "traffic": nullable(np.array(["light", "steady", "heavy", "gridlock"])[traffic],
                            sensors.random(n) < .028 + .05 * lag),
        "rating": nullable(np.clip(4.45 + .27 * skill + sensors.normal(0, .19, n), 1, 5).round(2),
                           unknown | (sensors.random(n) < .025)),
        "active_orders": nullable(pd.array(load, dtype="Int64"), unknown),
        "vehicle": nullable(np.array(["cycle", "motorbike", "car"])[vehicle], unknown),
        "delivery_minutes": minutes.round(2),
    })
    return frame.sort_values(["accepted_at", "order_id"], ignore_index=True)
