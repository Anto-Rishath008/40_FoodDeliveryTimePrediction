from pathlib import Path
import sys

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation"))
from contract import align, ID, ETA  # noqa: E402


def test_align():
    pred = pd.DataFrame({ID: [9, 8], ETA: [12., 14.]})
    assert align(pred, pd.Series([8, 9]), [ETA])[ETA].tolist() == [14., 12.]


@pytest.mark.parametrize("keys,values", [([0], [14]), ([0, 0], [3, 4]), ([1, 2], [3, 4]),
                                          ([0, 1], [3, 0]), ([0, 1], [float("inf"), 5]),
                                          ([0, 1], [float("nan"), 5])])
def test_reject_prediction(keys, values):
    with pytest.raises(ValueError):
        align(pd.DataFrame({ID: keys, ETA: values}), pd.Series([0, 1]), [ETA])
