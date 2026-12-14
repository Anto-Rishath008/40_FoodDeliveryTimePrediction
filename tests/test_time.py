from pathlib import Path
import sys

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "estimator"))
from train import START, folds  # noqa: E402


def test_pending_ties():
    origin = 56
    at = START + pd.Timedelta(days=origin)
    end = at + pd.Timedelta(days=14)
    frame = pd.DataFrame({"accepted_at": [at - pd.Timedelta(minutes=10)] * 2 + [at, end - pd.Timedelta(minutes=5), end],
                          "delivery_minutes": [9.99, 10, 30, 5, 30]})
    train, valid, counts = folds(frame, origin)
    assert train.tolist() == [True, False, False, False, False]
    assert valid.tolist() == [False, False, True, False, False]
    assert counts["pending_train"] == counts["pending_validation"] == 1
