"""Post-selection development checks. No model choices or calibration."""
from data import ORIGINS, ROOT, TARGET, WORK, FIELDS, dev, dump, seconds, split
from locked import NAME, predict, selection
from additive import Robust, features
import numpy as np
import pandas as pd


def get(name, origin):
    with np.load(WORK / f"{name}-{origin}.npz") as f:
        return f["pred"]


def main():
    selection()
    df = dev()
    t, y = seconds(df), df[TARGET].to_numpy()
    base, extra, pressure = (pd.read_parquet(WORK / (s+".parquet")) for s in ("baseline","extra","pressure"))
    tr, va = split(t,y,84)
    # Independently rebuild the full feature pipeline up to the end of this fold.
    result, audit = predict(df.iloc[:va[0]], df.iloc[va][FIELDS], 84)
    for name in ("release",NAME):
        np.testing.assert_allclose(result[name],get(name,84),rtol=0,atol=1e-7)
    x = features(NAME,base,extra,pressure)
    curve = {}
    for days in (7,21,42,84):
        use = tr[t[tr] >= (84-days)*86400]
        pred = Robust(NAME).fit(x.iloc[use], y[use]).predict(x.iloc[va]).clip(.01)
        curve[days] = dict(n=len(use), mae=float(np.abs(pred-y[va]).mean()))
        if days == 84:
            np.testing.assert_allclose(get(NAME,84),pred,rtol=0,atol=1e-7)
    ix = np.concatenate([split(t,y,day)[1] for day in ORIGINS])
    pred, old = [np.concatenate([get(key, day) for day in ORIGINS]) for key in (NAME,"release")]
    error = y[ix] - pred
    q = df.iloc[ix].reset_index(drop=True)
    adverse = (q.traffic=="gridlock") | (q.weather=="storm")
    groups = dict(overall=np.ones(len(ix),bool), idle=q.active_orders==0, loaded=q.active_orders==4,
                  regular=q.active_orders.notna(), unassigned=q.active_orders.isna(), long=q.distance_km>12,
                  short=q.distance_km<=4, known_prep=q.prep_minutes.notna(), missing_prep=q.prep_minutes.isna(),
                  complete=~q.isna().any(axis=1), incomplete=q.isna().any(axis=1), adverse=adverse.fillna(False))
    slices = {}
    for key, mask in groups.items():
        e = error[mask]
        slices[key] = dict(n=len(e), release=float(abs(y[ix]-old)[mask].mean()), mae=float(abs(e).mean()),
                           median=float(np.median(e)), residual_sd=float(e.std()),
                           p10_p90=np.quantile(e,[.10,.90]).tolist(), p90_abs=float(np.quantile(abs(e),.9)))
    # Adjacent disjoint matches within exact discrete categories and narrow continuous bins.
    # Inexact matching leaves covariate variation. This is explicitly not a noise bound.
    complete = q.loc[groups["complete"]].copy()
    keys = pd.DataFrame(dict(vehicle=complete.vehicle, traffic=complete.traffic, weather=complete.weather,
                            active=complete.active_orders, distance=np.floor(complete.distance_km*2),
                            prep=np.floor(complete.prep_minutes/2), rating=np.floor(complete.rating*2),
                            load=np.floor(pressure.prev_fast.iloc[ix].to_numpy()[complete.index] /
                                          (12 * extra.zone_size.iloc[ix].to_numpy()[complete.index]) / 5)))
    ids = keys.groupby(list(keys.columns)).ngroup()
    rank = ids.groupby(ids).cumcount()
    pairs = pd.DataFrame(dict(g=ids,k=rank//2,i=keys.index)).groupby(["g","k"]).i.agg(["first","last"])
    a, b = pairs.loc[pairs["first"]!=pairs["last"]].to_numpy().T
    paired = dict(n=len(a), actual_gap=float(abs(y[ix[a]]-y[ix[b]]).mean()),
                  predicted_gap=float(abs(pred[a]-pred[b]).mean()),
                  median_days_between=float(np.median((t[ix[b]]-t[ix[a]])/86400)))
    # Shared residual signal beyond time drift using pairs within the same unit.
    def cov(group):
        z = pd.DataFrame(dict(g=group,e=error-error.mean()))
        stats = z.groupby("g").e.agg(["sum","size"])
        return float(((stats["sum"]**2).sum()-(z.e**2).sum()) /
                     (stats["size"]*(stats["size"]-1)).sum())
    grouping = dict(merchant=cov(q.merchant_id), zone_quarter=cov((t[ix]//900)*12 + q.zone),
                    day=cov(t[ix]//86400), variance=float(np.var(error)))
    out = dict(origin84_replay=audit, recent_days_learning_curve=curve, slices=slices, pairs=paired,
               residual_pair_covariance=grouping,
               max_abs_sign_corr_extra=float(extra.iloc[ix].corrwith(pd.Series(np.sign(error),index=ix)).abs().max()))
    dump(ROOT / "research/diagnostics.json",out)
    print(json_compact(out))


def json_compact(out):
    return {k:v for k,v in out.items() if k!="slices"}


if __name__ == "__main__":
    main()
