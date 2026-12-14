import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "synth"))
from split import partition, sha  # noqa: E402


def population():
    t = pd.Timestamp("2025-01-06", tz="Asia/Kolkata")
    frame = pd.DataFrame({"accepted_at": t + pd.to_timedelta([0, 0, 1, 2, 3], unit="D"),
                          "order_id": range(5), "delivery_minutes": [10.] * 5})
    cfg = dict(day_zero_ist="2025-01-06", dev_days=2, dev_orders=3, test_orders=2,
               end_day=4, festival_half_open_days=[2, 3])
    return frame, cfg


def test_split_ties_midnight_and_redaction():
    dev, late, truth, festive = partition(*population())
    assert dev.order_id.tolist() == [0, 1, 2]
    assert late.order_id.tolist() == truth.order_id.tolist() == [3, 4]
    assert festive.tolist() == [True, False]
    assert "delivery_minutes" not in late


@pytest.mark.parametrize("defect", ["duplicate", "ordering", "boundary", "festival", "invalid"])
def test_reject(defect):
    frame, cfg = population()
    if defect == "duplicate":
        frame.loc[4, "order_id"] = 0
    elif defect == "ordering":
        frame = frame.iloc[::-1]
    elif defect == "boundary":
        cfg["dev_days"] = 3
    elif defect == "festival":
        cfg["festival_half_open_days"] = [1, 3]
    else:
        frame.loc[0, "delivery_minutes"] = float("inf")
    with pytest.raises(ValueError):
        partition(frame, cfg)


def test_fingerprints():
    seal = json.loads((ROOT / "seal.json").read_text())
    for name, expected in seal["source"].items():
        assert sha(ROOT / name) == expected
    assert sum(x["count"] for x in seal["slices"].values()) == seal["files"]["quotes"]["count"]
