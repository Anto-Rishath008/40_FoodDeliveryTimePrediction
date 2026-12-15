"""Small networks for smooth travel interactions, trained in minutes."""
from data import WORK
import os
import sys
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
try:
    import torch
except ImportError:
    # Local Windows setup has a CUDA wheel in the system 3.12 installation.
    sys.path.append(str(Path(sys.base_prefix) / "Lib/site-packages"))
    import torch
from torch import nn

torch.use_deterministic_algorithms(True)
torch.set_num_threads(4)


def representation(name, b, a, p):
    if name == "net_base":
        return b.astype(np.float32)
    keys = "distance_km rating active_orders vehicle_cycle vehicle_car weekend".split()
    x = b[keys].copy()
    x["rider_missing"] = b.vehicle_cycle + b.vehicle_motorbike + b.vehicle_car == 0
    x["traffic_missing"] = a.traffic_level.isna()
    x["weather_missing"] = a.weather_level.isna()
    if name == "net_scale":
        x["vehicle_missing"] = x.pop("rider_missing").astype("f")
        for key in ("prep_filled","prep_absent","usual_long","weather_filled","traffic_filled",
                    "clock","distance_cycle","zone_size","z30_active","z30_traffic","cq_weather"):
            x[key] = a[key]
        share = a.zone_size.clip(.035,.16)*12
        for key in ("n15_1","n15_2","n15_3","n15_4","prev_slow","prev_fast"):
            x[key] = p[key] / share
        weight = a.zq_n / (a.zq_n+3)
        for key in ("traffic","active","prep"):
            x["recent_"+key] = weight * a["zq_"+key].fillna(a["z30_"+key]) + (1-weight) * a["z30_"+key]
        x["zone_obs"] = weight
        x["traffic_dist"] = x.distance_km * x.traffic_filled.fillna(1.5)
        x["weather_dist"] = x.distance_km * x.weather_filled.fillna(.25)
        x["car_dist"] = x.distance_km * x.vehicle_car
        x["demand_dist"] = x.distance_km * x.prev_fast
        x["demand_rider"] = x.vehicle_missing * x.prev_fast
        x["demand_prep"] = x.prep_absent * x.prev_fast
        return x.astype(np.float32)
    if name != "net_small":
        for col in b.columns:
            if col.startswith("zone_"):
                x[col] = b[col]
    cols = ("prep_filled prep_absent usual_long weather_filled traffic_filled distance_cycle "
            "clock zq_traffic zq_active zq_prep zq_n zone_size").split()
    if name in ("net_full", "net_l1", "net_wide"):
        cols += ("zlastq_weather z30_traffic z30_active z30_prep c30_active c30_traffic "
                 "c30_n cq_weather rate z90_n zq_unassigned long_load").split()
    for col in cols:
        x[col] = a[col]
    x["active_dist"] = b.distance_km * b.active_orders.fillna(1)
    x["traffic_dist"] = b.distance_km * a.traffic_filled.fillna(1.5)
    x["weather_dist"] = b.distance_km * a.weather_filled.fillna(.25)
    for col in ["n15_1", "n15_2", "prev_hour", "prev_slow", "prev_fast"]:
        x[col] = p[col]
    x["relative"] = p.prev_slow / (a.zone_size + .01)
    if name in ("net_full", "net_l1", "net_wide"):
        for i in (3, 4, 5, 6, 7, 8):
            x[f"lag_{i}"] = p[f"n15_{i}"]
    return x.astype(np.float32)


class Neural:
    def __init__(self, name, seed=740):
        self.name, self.seed = name, seed
        self.device = "cuda" if torch.cuda.is_available() else "cpu"

    def scale(self, x):
        return np.nan_to_num((x - self.center) / self.spread).clip(-10, 10)

    def fit(self, x, y):
        torch.manual_seed(self.seed)
        self.center = np.nanmean(x, axis=0, dtype=np.float64).astype("f")
        self.spread = np.nanstd(x, axis=0, dtype=np.float64).clip(.03).astype("f")
        self.loc = float(np.median(y))
        z = torch.as_tensor(self.scale(x), device=self.device, dtype=torch.float32)
        target = torch.as_tensor((y-self.loc)/15, device=self.device, dtype=torch.float32)
        w = 192 if self.name == "net_wide" else 96
        self.model = nn.Sequential(nn.Linear(z.size(1), w), nn.SiLU(), nn.Linear(w, w // 2),
                                   nn.SiLU(), nn.Linear(w // 2, 2 if self.name == "net_scale" else 1)).to(self.device)
        opt = torch.optim.AdamW(self.model.parameters(), lr=.004, weight_decay=.03, fused=self.device=="cuda")
        epochs = 26
        sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs, eta_min=.00015)
        for epoch in range(epochs):
            beta = .015 if self.name=="net_l1" else (.45 if epoch < 6 else .17)
            for ix in torch.randperm(len(x), device=self.device).split(4096):
                opt.zero_grad(set_to_none=True)
                pred = self.model(z.index_select(0,ix)).squeeze(-1)
                if self.name == "net_scale":
                    # Smoothed Laplace loss with a learned positive error scale.
                    scale = nn.functional.softplus(pred[:,1]) + .08
                    difference = pred[:,0] - target.index_select(0,ix)
                    loss = ((difference.square() + (.25 if epoch < 5 else .08)**2).sqrt()/scale + scale.log()).mean()
                else:
                    loss = nn.functional.smooth_l1_loss(pred, target.index_select(0,ix), beta=beta)
                loss.backward()
                opt.step()
            sched.step()
        self.model.eval()
        if self.device == "cuda":
            torch.cuda.synchronize()
        return self

    @torch.inference_mode()
    def predict(self, x):
        z = torch.as_tensor(self.scale(x), dtype=torch.float32, device=self.device)
        return self.model(z)[:,0].cpu().numpy().astype(float) * 15 + self.loc


def predict_net(name, base, tr, va, y):
    a = pd.read_parquet(WORK / "extra.parquet")
    p = pd.read_parquet(WORK / "pressure.parquet")
    values = representation(name, base, a, p).to_numpy(np.float32)
    xt, xv = values[tr], values[va]
    start = perf_counter()
    model = Neural(name).fit(xt, y)
    at = perf_counter()
    pred = model.predict(xv)
    return pred, at-start, perf_counter()-at
