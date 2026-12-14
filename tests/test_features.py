from pathlib import Path
import sys

import pandas as pd
from pandas.testing import assert_frame_equal

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estimator"))
from features import matrix, raw  # noqa: E402


def test_quote_contract_and_ist_rollover():
    frame = pd.DataFrame(dict(accepted_at=["2025-01-05T18:29:59Z", "2025-01-05T18:30:00Z"],
                              distance_km=4., prep_minutes=None, rating=None, active_orders=None,
                              weather=None, traffic="unknown", vehicle=None, zone=0))
    values = raw(frame)
    assert values.hour.tolist() == ["23", "0"]
    assert values.weekday.tolist() == ["6", "0"]
    features = matrix(frame, "raw")
    assert features.filter(regex="^traffic_").to_numpy().sum() == 0
    assert features.prep_minutes.isna().all()
    assert_frame_equal(features, matrix(frame.assign(order_id=100, delivery_minutes=50, merchant_id=1,
                                                   festival=True, actual_prep=10), "raw"))
