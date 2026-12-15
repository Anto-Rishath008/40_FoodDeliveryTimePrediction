"""Locked supplementary trials. The forecast container has no simulator or future labels."""

import hashlib
import json
import sys
from pathlib import Path

sys.path[:0] = ["/app/research", "/app/synth"]
from data import FIELDS, START, TARGET, baseline_features, dump, read, sha  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

PARENT = "efd643d61556c230efb3582f825576060fddab86"
CFG = json.loads(Path("protocol.json").read_text())
FIT = START + pd.Timedelta(days=98)
CUT = START + pd.Timedelta(days=112)
WORLDS = (1, 2, 3)
OUT = Path("/out")


def seeds():
    return [
        int.from_bytes(hashlib.sha256(f"eta-reliability-v1/{PARENT}/{i}".encode()).digest()[:4], "big")
        for i in WORLDS
    ]


def inputs(folder, i):
    train, test = read(folder / f"{i}-train.csv"), read(folder / f"{i}-quotes.csv", False)
    assert (len(train), len(test)) == (500000, 136000)
    assert START <= train.accepted_at.min() <= train.accepted_at.max() < CUT <= test.accepted_at.min()
    assert test.accepted_at.max() < START + pd.Timedelta(days=140)
    quotes = pd.concat([train[FIELDS], test], ignore_index=True)
    assert quotes.order_id.is_unique and quotes.accepted_at.dt.floor("s").equals(quotes.accepted_at)
    done = train.accepted_at + pd.to_timedelta((train[TARGET] * 60000).round(), unit="ms")
    tr = np.flatnonzero((train.accepted_at < FIT) & (done < FIT))
    cal = np.flatnonzero((train.accepted_at >= FIT) & (done < CUT))
    counts = dict(fit=len(tr), calibration=len(cal), pending=len(train) - len(tr) - len(cal))
    return quotes, train[TARGET].to_numpy(), tr, cal, counts


def seal():
    from split import generate, partition

    previous = json.loads(Path("previous.json").read_text())["worlds"]
    assert len({CFG["seed"], *(w["seed"] for w in previous.values()), *seeds()}) == 7
    records = []
    for i, seed in zip(WORLDS, seeds(), strict=True):
        cfg = dict(CFG, seed=seed)
        record = dict(seed=seed)
        for key, frame in zip(("train", "quotes", "truth"), partition(generate(cfg), cfg)[:3], strict=True):
            dest = OUT / ("hidden" if key == "truth" else "available") / f"{i}-{key}.csv"
            frame.to_csv(
                dest,
                index=False,
                lineterminator="\n",
                date_format="%Y-%m-%dT%H:%M:%SZ",
                float_format="%.2f",
                na_rep="",
            )
            record[key] = sha(dest)
        record["counts"] = inputs(OUT / "available", i)[-1]
        records.append(record)
        print("Sealed", i, record["counts"])
    dump(OUT / "inputs.json", records)


def radius(values):
    rank = (4 * (len(values) + 1) + 4) // 5
    assert 1 <= rank <= len(values) and np.isfinite(values).all()
    return np.sort(values)[rank - 1]


def predict(i):
    from trees import create
    from additive import Robust, features
    from context import enriched
    from pressure import demand
    from lightgbm import LGBMClassifier, LGBMRegressor
    from sklearn.isotonic import IsotonicRegression

    folder = Path("/available")
    assert not Path("/hidden").exists() and not Path("synth").exists()
    record = json.loads(Path("inputs.json").read_text())[i - 1]
    for name in ("train", "quotes"):
        assert sha(folder / f"{i}-{name}.csv") == record[name]
    q, y, tr, cal, counts = inputs(folder, i)
    assert record["counts"] == counts
    future = np.arange(len(y), len(q))
    predict_on = np.r_[cal, future]
    n = len(cal)
    base = baseline_features(q)
    choice = json.loads(Path("estimator/choice.json").read_text())
    spec = choice["runs"][choice["selected"]]
    assert list(base) == choice["columns"] and spec["features"] == "all"
    x = base.iloc[tr]
    result = pd.DataFrame(dict(order_id=q.order_id.to_numpy()[future], median=np.median(y[tr])))
    tree = create(spec["family"], spec["params"], CFG["fit_seed"]).fit(x, y[tr])
    result["hist"] = tree.predict(base.iloc[future]).clip(0.01)
    name = "spline_relative"
    z = features(name, base, enriched(q), demand(q))
    spline = Robust(name).fit(z.iloc[tr], y[tr]).predict(z).clip(0.01)
    del z
    result["spline"] = spline[future]
    residual = y[tr] - spline[tr]
    params = dict(
        n_estimators=100,
        num_leaves=15,
        learning_rate=0.06,
        min_child_samples=200,
        random_state=CFG["fit_seed"],
        deterministic=True,
        force_col_wise=True,
        verbosity=-1,
        n_jobs=8,
    )

    def adjust(loss, **kwargs):
        model = LGBMRegressor(objective=loss, **kwargs, **params).fit(x, residual)
        return spline[predict_on] + model.predict(base.iloc[predict_on])

    result["hybrid"] = adjust("regression_l1")[n:].clip(0.01)
    lo, hi = np.sort([adjust("quantile", alpha=a) for a in (0.1, 0.9)], axis=0)
    shift = radius(np.maximum(lo[:n] - y[cal], y[cal] - hi[:n]))
    fixed = radius(np.abs(y[cal] - spline[cal]))
    for k, left, right in (
        ("fixed", spline[future] - fixed, spline[future] + fixed),
        ("raw", lo[n:], hi[n:]),
        ("cqr", lo[n:] - shift, hi[n:] + shift),
    ):
        assert (left.clip(0) <= right).all()
        result[k + "_lo"], result[k + "_hi"] = left.clip(0), right
    clf = LGBMClassifier(objective="binary", **params).fit(x, residual > 10)
    risk = clf.predict_proba(base.iloc[predict_on])[:, 1]
    event = y[cal] - spline[cal] > 10
    iso = IsotonicRegression(out_of_bounds="clip").fit(risk[:n], event.astype(float))
    result["prior"], result["risk"], result["iso"] = event.mean(), risk[n:], iso.predict(risk[n:])
    cells = pd.DataFrame(dict(zone=q.zone, hour=base.hour, count=base.arrivals_60))
    thresholds = cells.iloc[tr].groupby(["zone", "hour"])["count"].quantile(0.95, interpolation="higher")
    threshold = thresholds.reindex(pd.MultiIndex.from_frame(cells.iloc[future][["zone", "hour"]])).to_numpy()
    assert np.isfinite(threshold).all()
    result["alert"] = (base.arrivals_60.to_numpy()[future] > threshold).astype(int)
    assert len(result) == 136000 and np.isfinite(result.to_numpy()).all()
    dest = OUT / f"{i}.csv"
    result.to_csv(dest, index=False, lineterminator="\n")
    print("Forecast", i, sha(dest))


def summarize(frame, bins=False):
    y = frame[TARGET].to_numpy()
    event = (y - frame.spline.to_numpy() > 10).astype(float)
    m = dict(n=len(y), alert=frame.alert.mean(), event=event.mean())
    m["mae"] = {k: np.abs(y - frame[k]).mean() for k in ("median", "hist", "spline", "hybrid")}
    for k in ("fixed", "raw", "cqr"):
        lo, hi = frame[k + "_lo"].to_numpy(), frame[k + "_hi"].to_numpy()
        miss = np.maximum.reduce([lo - y, y - hi, np.zeros(len(y))])
        m[k] = dict(
            coverage=(miss == 0).mean(),
            width=(hi - lo).mean(),
            low=(y < lo).mean(),
            high=(y > hi).mean(),
            score=(hi - lo + 10 * miss).mean(),
        )
    for k in ("prior", "risk", "iso"):
        p = frame[k].to_numpy()
        assert np.all((0 <= p) & (p <= 1))
        b = np.minimum(9, (p * 10).astype(int))
        counts = np.bincount(b, minlength=10)
        sums, hits = (np.bincount(b, weights=a, minlength=10) for a in (p, event))
        m[k] = dict(mean=p.mean(), brier=np.square(p - event).mean(), ece=np.abs(sums - hits).sum() / len(y))
        if bins and k == "iso":
            m[k]["bins"] = [
                dict(n=int(c), predicted=s / c if c else None, observed=h / c if c else None)
                for c, s, h in zip(counts, sums, hits, strict=True)
            ]
    return m


def score():
    manifest = json.loads(Path("inputs.json").read_text())
    locks = json.loads(Path("forecasts.json").read_text())
    for i in WORLDS:
        assert sha(Path(f"/pred/{i}.csv")) == locks[i - 1]
        assert sha(Path(f"/available/{i}-quotes.csv")) == manifest[i - 1]["quotes"]
        assert sha(Path(f"/hidden/{i}-truth.csv")) == manifest[i - 1]["truth"]
    trials, blocks = [], []
    for i in WORLDS:
        quotes = read(Path(f"/available/{i}-quotes.csv"), False)
        target = pd.read_csv(f"/hidden/{i}-truth.csv")
        f = pd.read_csv(f"/pred/{i}.csv", float_precision="round_trip")
        assert f.order_id.equals(target.order_id) and f.order_id.equals(quotes.order_id)
        assert len(f) == 136000 and np.isfinite(target[TARGET]).all()
        f[TARGET] = target[TARGET]
        f["missing"] = quotes.prep_minutes.isna()
        f["unassigned"] = quotes.vehicle.isna()
        f["week"] = (quotes.accepted_at - CUT).dt.days // 7
        gain = (f.spline - f[TARGET]).abs() - (f.hybrid - f[TARGET]).abs()
        blocks.extend([[gain[f.week == j].sum(), int((f.week == j).sum())] for j in range(4)])
        trials.append(f)
    all_rows = pd.concat(trials, ignore_index=True)
    masks = dict(
        ordinary=all_rows.week != 2,
        festival=all_rows.week == 2,
        missing_prep=all_rows.missing,
        unassigned=all_rows.unassigned,
        alert=all_rows.alert == 1,
        no_alert=all_rows.alert == 0,
    )
    groups = {k: summarize(all_rows[v], True) for k, v in masks.items()}
    groups["overall"] = summarize(all_rows, True)
    draws = np.random.default_rng(72131).integers(0, 4, (10000, 12)) + np.repeat([0, 4, 8], 4)
    sampled = np.array(blocks)[draws].sum(axis=1)
    bounds = np.percentile(sampled[:, 0] / sampled[:, 1], [2.5, 97.5])
    dump(
        OUT / "results.json",
        dict(
            groups=groups,
            trials=[summarize(t) for t in trials],
            weekly_gain_and_n=blocks,
            paired_ci95=bounds.tolist(),
        ),
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    stage = sys.argv[1]
    if stage == "seal":
        seal()
    elif stage == "score":
        score()
    else:
        predict(int(stage))
