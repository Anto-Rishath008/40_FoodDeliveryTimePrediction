"""Small temporal and decision tests, independent of any challenge data."""
from data import FIELDS, START, baseline_features, split
from context import enriched
from pressure import demand
from additive import features
from locked import NAME, selection
from secondary import configuration, interval, passes, summary
import numpy as np
import pandas as pd
import pytest


def example():
    t = [0, 30, 890, 900, 900, 910, 1800, 3600, 7200]
    return pd.DataFrame(dict(order_id=np.arange(len(t)),accepted_at=START+pd.to_timedelta(t,unit="s"),
                             zone=1, merchant_id=13, distance_km=5., prep_minutes=np.arange(len(t))+8.,
                             weather="rain",traffic="light",rating=4.,active_orders=2.,vehicle="car"))[FIELDS]


def test_windows_and_completed_intervals():
    x = example()
    b, a, p = baseline_features(x), enriched(x), demand(x)
    assert b.arrivals_15.iloc[3:5].tolist() == [3,3]
    assert b.arrivals_15.iloc[6] == 3
    assert b.arrivals_60.iloc[7] == 7
    assert np.isnan(b.recent_prep.iloc[0])
    assert b.usual_prep.iloc[4] == 9.
    assert p.n15_1.iloc[3:5].tolist()==[3,3]
    assert p.n15_1.iloc[6] == 3 and p.n15_2.iloc[6]==3
    assert a.zq_n.iloc[4]==0 and a.zq_n.iloc[5]==2


def pipeline(x):
    return features(NAME,baseline_features(x),enriched(x),demand(x))


def test_future_tie_and_id_invariance():
    x = example()
    original = pipeline(x)
    x.loc[4:,["prep_minutes","active_orders","merchant_id","zone"]]=[75.,4.,30,4]
    x.loc[4:,["traffic","weather"]]=["gridlock","storm"]
    x.order_id += 831
    pd.testing.assert_frame_equal(original.iloc[:4],pipeline(x).iloc[:4])
    pd.testing.assert_frame_equal(original.iloc[:4],pipeline(x.iloc[:4]))
    with pytest.raises(AssertionError):
        pipeline(x.assign(delivery_minutes=20.))


def test_delayed_labels_and_mature_evaluation():
    cut = 56*86400
    t = cut+np.array([-121,-120,-119,0,0,14*86400-1,14*86400])
    tr,va = split(t,np.full(7,2.),56)
    assert tr.tolist()==[0] and va.tolist()==[3,4,5]


def test_selection_and_config():
    assert selection()["selected"]==NAME
    assert configuration()["dev_days"]==112


def test_statistics():
    loss = np.array([[2.,1.],[5.,3.],[5.,6.]])
    assert np.isclose(summary(loss)["saving"],2/3)
    blocks = np.tile(np.array([2.,3.]),(3,4,1))
    np.testing.assert_allclose(interval(blocks),[2/3,2/3])
    out = {k:summary(loss) for k in ("all","ordinary","festival")}
    assert passes(out,[out]*3,[.1,.3],True)
    assert not passes(out,[out]*3,[-.01,.3],True)
    assert not passes(out,[out]*3,[.1,.3],False)
    assert not passes(out,[out,out,dict(all=dict(saving=0.))],[.1,.3],True)
    assert not passes(dict(out,festival=dict(saving=-.051)),[out]*3,[.1,.3],True)
