from pathlib import Path
import sys

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "evaluation"))
from score import daily_sensitivity, summarize, ETA  # noqa: E402


def test_known_units_sign_and_paired_days():
    frame = pd.DataFrame({ETA: [4., 10., 11.], "delivery_minutes": [16., 8., 10.],
                          "median": 9., "ridge": 8., "mean": 12., "traffic": ["light", None, "gridlock"],
                          "day": ["a", "b", "b"]})
    s = summarize(frame)
    assert s["mae"] == 5 and s["signed"] == -3
    assert s["under_by_over_10"] == pytest.approx(1/3)
    assert s["gain_minutes"]["median"] == -2
    days = {d: summarize(rows) for d, rows in frame.groupby("day")}
    assert daily_sensitivity(days)["median"]["days_won"] == 0
