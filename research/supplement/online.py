"""Matched request benchmarks. Warm private connection, local feature construction and scoring."""
from recheck import OUT,ROOT,NAME,inputs,baseline_features,dump
from parity import ONE,load_weights,predict,transform,setup
from db import isolated
from api import Quote
from experiment import release
from refit import selected
from time import perf_counter
import numpy as np
import pandas as pd
import psycopg

QUERIES = [(ROOT/f"warehouse/live_{key}.sql").read_text() for key in ("zone","merchant")]


def request(q):
    fields = {k: (None if pd.isna(v) else v) for k,v in q.items() if k!="order_id"}
    fields["accepted_at"] = fields["accepted_at"].isoformat()
    if fields["active_orders"] is not None:
        assert float(fields["active_orders"]).is_integer()
        fields["active_orders"] = int(fields["active_orders"])
    return fields


def live(conn,fields,model,candidate,watermark):
    start = perf_counter()
    q = Quote.model_validate(fields)
    if q.accepted_at>watermark or q.accepted_at.microsecond:
        raise ValueError("Missing history or unsupported timestamp resolution")
    fields = q.model_dump()
    at = perf_counter()
    if candidate:
        row = conn.execute(ONE,(q.accepted_at,q.zone,q.merchant_id)).fetchone()
    else:
        args = {"at":q.accepted_at,"zone":q.zone,"merchant_id":q.merchant_id}
        for sql in QUERIES:
            fields.update(conn.execute(sql,args).fetchone())
    sql = perf_counter()-at
    if candidate:
        x = transform(pd.DataFrame([fields]),pd.DataFrame([row]))
        minutes = predict(x,model)[0]
    else:
        minutes = selected(model,pd.DataFrame([fields]))[0]
    return float(minutes),[sql*1000,(perf_counter()-start)*1000]


def bench():
    q,idx,y = inputs(1)
    base = baseline_features(q)
    bundle = dict(tree=release().fit(base.iloc[idx],y),features="all",columns=base.columns.tolist())
    weights = load_weights()
    f = q.iloc[500000:].reset_index(drop=True)
    pred = pd.read_csv(OUT/"1-pred.csv")
    assert f.order_id.equals(pred.order_id)
    # Systematic sample plus edge cases: ties, missing inputs and exact slot boundaries.
    take = set(np.linspace(0,len(f)-1,120,dtype=int).tolist())
    for mask in (f.accepted_at.duplicated(),f.active_orders.isna(),f.prep_minutes.isna(),f.weather.isna(),
                 f.traffic.isna(),(f.accepted_at.dt.minute%15==0)&(f.accepted_at.dt.second==0)):
        take.update(np.flatnonzero(mask)[:6].tolist())
    tick = f.accepted_at.max().to_pydatetime()
    times = {"release":[],NAME:[]}
    errors = {"release":[],NAME:[]}
    with isolated(OUT) as (conn,params):
        setup(conn,q)
        conn.row_factory = psycopg.rows.dict_row
        conn.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
        conn.execute("SET LOCAL statement_timeout='3s'")
        rows = [request(f.iloc[i].to_dict()) for i in sorted(take)]
        for j,i in enumerate(sorted(take)):
            for key in (["release",NAME] if j%2==0 else [NAME,"release"]):
                model = weights if key==NAME else bundle
                if j==0:
                    live(conn,rows[j],model,key==NAME,tick)
                p,elapsed = live(conn,rows[j],model,key==NAME,tick)
                times[key].append(elapsed)
                errors[key].append(abs(p-pred[key].iloc[i]))
        report = {}
        for key in times:
            sql,total = np.percentile(times[key],[50,95],axis=0).T
            report[key] = dict(n=len(take),sql_p50_p95_ms=sql.tolist(),total_p50_p95_ms=total.tolist(),
                               max_abs_minutes=float(max(errors[key])))
            print(key,report[key],flush=True)
            assert max(errors[key])<1e-5
        cold = dict(rows[0],merchant_id=2147483647,prep_minutes=None,vehicle=None,active_orders=None,
                    rating=None,weather=None,traffic=None)
        report["cold_missing"] = live(conn,cold,weights,True,tick)[0]
        unusual = dict(rows[0],distance_km=100.,prep_minutes=240.,vehicle="cycle",rating=1.,
                       active_orders=10,weather="storm",traffic="gridlock")
        report["edge_case"] = {key:live(conn,unusual,model,key==NAME,tick)[0]
                               for key,model in (("release",bundle),(NAME,weights))}
        checks = 0
        for bad in (dict(rows[0],accepted_at=(tick+pd.Timedelta(seconds=1)).isoformat()),
                    dict(rows[0],accepted_at=tick.replace(microsecond=1).isoformat()),
                    dict(rows[0],distance_km=-1),dict(rows[0],delivery_minutes=30)):
            try:
                live(conn,bad,weights,True,tick)
            except ValueError:
                checks += 1
        assert checks==4 and np.isfinite(report["cold_missing"])
        report["rejected"] = checks
        # Production accepts sub-second timestamps. The historical research key truncates them.
        pair = q.iloc[:2].copy()
        pair["zone"] = 1
        pair["accepted_at"] = [tick.replace(microsecond=i) for i in (1,2)]
        assert Quote.model_validate(request(pair.iloc[1].to_dict()))
        report["subsecond_prior_expected"] = 1
        report["subsecond_prior_research"] = int(baseline_features(pair).arrivals_15.iloc[1])
        conn.execute("ROLLBACK")
    dump(OUT/"online.json",report)
    print(report)


if __name__=="__main__":
    bench()
