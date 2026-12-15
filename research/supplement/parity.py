"""Exercise quote-only PostgreSQL history, independently of research history functions."""
from recheck import NAME, OUT, ROOT, inputs, dump
from db import isolated
from context import enriched
from pressure import demand
from additive import features
from features import matrix
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
LOOKUP = (HERE/"lookup.sql").read_text()
ONE = """SELECT h.* FROM (SELECT %s::timestamptz at_time, %s::smallint zone, %s::integer merchant_id) req
          CROSS JOIN LATERAL (""" + LOOKUP + ") h"
BULK = """SELECT req.seq, h.* FROM (SELECT seq,accepted_at at_time,zone,merchant_id FROM orders
          WHERE seq>=500000) req CROSS JOIN LATERAL (""" + LOOKUP + ") h"
COLUMNS = ["accepted_at","zone","merchant_id","prep_minutes","traffic","weather","active_orders"]


def setup(conn,quotes):
    conn.execute("SET work_mem='64MB'")
    conn.execute("""CREATE TABLE orders(seq integer PRIMARY KEY, accepted_at timestamptz,zone smallint,
                 merchant_id integer,prep_minutes numeric(6,2),traffic text,weather text,active_orders float8)""")
    with conn.cursor().copy("COPY orders FROM STDIN WITH (FORMAT CSV)") as cp:
        for start in range(0,len(quotes),50000):
            cp.write(quotes.iloc[start:start+50000][COLUMNS].to_csv(header=False,lineterminator="\n"))
    t = perf_counter()
    conn.execute((HERE/"state.sql").read_text(),prepare=False)
    for table in ("state","orders"):
        conn.execute("VACUUM ANALYZE "+table)
    return dict(seconds=perf_counter()-t,mib={k:float(conn.execute(
        "SELECT pg_total_relation_size(%s::regclass)/1048576.0",(k,)).fetchone()[0])
        for k in ("orders","state")})


def transform(q,raw,b=None):
    # Use the unchanged final feature algebra. All prior observations come from SQL.
    a = raw.astype(float).copy()
    local = q.accepted_at.dt.tz_convert("Asia/Kolkata")
    a["clock"] = (local.dt.hour*3600 + local.dt.minute*60 + local.dt.second)/3600
    a["traffic_level"] = q.traffic.map(dict(light=0,steady=1,heavy=2,gridlock=3)).astype(float)
    a["weather_level"] = q.weather.map(dict(dry=0,rain=1,storm=2)).astype(float)
    a["weather_filled"] = a.weather_level.fillna(a.zq_weather)
    a["traffic_filled"] = a.traffic_level.fillna(a.zlastq_traffic)
    a["prep_filled"] = q.prep_minutes.astype(float).fillna(a.usual_long)
    a["prep_absent"] = q.prep_minutes.isna()
    a["zone_size"] = (a.zn+100)/(a.cn+1200)
    a["rate"] = (a.z30_n+3)/(a.c30_n*a.zone_size+3)
    p = a[[f"n15_{i}" for i in range(1,9)]].copy()
    for key,decay in (("prev_slow",.75),("prev_fast",.45)):
        p[key] = sum(p[f"n15_{i}"]*decay**(i-1) for i in range(1,9))
    if b is None:
        b = matrix(q,"calendar")
    return features(NAME,b,a.astype("f"),p.astype("f"))


def load_weights():
    with np.load(OUT/"spline.npz") as m:
        return m["columns"].tolist(),m["coef"],float(m["intercept"])


def predict(x,weights):
    cols,coef,bias = weights
    if list(x)!=cols or not np.isfinite(x.to_numpy()).all():
        raise ValueError("Invalid candidate vector")
    return np.maximum(.01,x.to_numpy()@coef+bias)


def verify():
    q,_,_ = inputs(1)
    f = q.iloc[500000:].reset_index(drop=True)
    weights = load_weights()
    with isolated(OUT) as (conn,_):
        report = dict(server=conn.execute("SHOW server_version").fetchone()[0],state=setup(conn,q))
        print("state",report,flush=True)
        with conn.cursor() as cur:
            cur.execute(ONE,(f.accepted_at.iloc[0].to_pydatetime(),int(f.zone.iloc[0]),int(f.merchant_id.iloc[0])))
            row = pd.DataFrame([cur.fetchone()],columns=[c.name for c in cur.description])
        assert np.isfinite(predict(transform(f.iloc[:1],row),weights)).all()
        start = perf_counter()
        with (OUT/"lookup.csv").open("wb") as sink, conn.cursor().copy(
                "COPY ("+BULK+") TO STDOUT WITH (FORMAT CSV,HEADER)") as cp:
            for block in cp:
                sink.write(block)
        report["sql_s"] = perf_counter()-start
    compare(q,f,weights,report)


def compare(q,f,weights,report):
    raw = pd.read_csv(OUT/"lookup.csv").sort_values("seq").reset_index(drop=True)
    assert np.array_equal(raw.seq,np.arange(500000,636000))
    b = matrix(f,"calendar")
    actual = transform(f,raw,b)
    expected = features(NAME,b,enriched(q).iloc[500000:].reset_index(drop=True),
                        demand(q).iloc[500000:].reset_index(drop=True))
    assert list(expected)==list(actual)==weights[0]
    delta = np.abs(actual.to_numpy()-expected.to_numpy())
    forecast = pd.read_csv(OUT/"1-pred.csv")
    assert forecast.order_id.equals(f.order_id)
    err = abs(predict(actual,weights)-forecast[NAME].to_numpy())
    report.update(rows=len(f),columns=len(actual.columns),max_feature_diff=float(delta.max()),
                  features_above_1e_5=int((delta>1e-5).sum()),max_prediction_diff=float(err.max()),
                  predictions_above_1e_5=int((err>1e-5).sum()),tie_rows=int(f.accepted_at.duplicated(keep=False).sum()),
                  columns_with_roundoff=[c for j,c in enumerate(actual) if delta[:,j].max()>0])
    print(report)
    assert delta.max()<=1e-5 and err.max()<=1e-5
    dump(OUT/"parity_check.json",report)


if __name__=="__main__":
    verify()
