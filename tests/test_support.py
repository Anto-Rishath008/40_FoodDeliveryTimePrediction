"""The advisory range check must never feed back into prediction."""
import json
from pathlib import Path

import pytest

import api
from review.support import FIELDS, observed_ranges


def test_masked_rows_and_missing_measurements():
    low = dict.fromkeys(FIELDS, "0")
    high = dict.fromkeys(FIELDS, "4")
    rows = [dict(low, delivery_minutes="1", prep_minutes=""),
            dict(high, delivery_minutes="2"),
            dict(high, delivery_minutes="", active_orders="9")]
    profile = observed_ranges(rows)
    assert profile["eligible_rows"] == 2
    assert profile["limits"]["active_orders"] == [0, 4]
    assert profile["limits"]["prep_minutes"] == [4, 4]


@pytest.mark.parametrize("field", FIELDS)
def test_limits_include_both_edges_and_ignore_nulls(field):
    values = dict.fromkeys(FIELDS)
    lo, hi = api.SUPPORT["limits"][field]
    for value in (None, lo, hi):
        assert api.outside_fit_range({**values, field: value}) == {}
    for value in (lo - .01, hi + .01):
        assert api.outside_fit_range({**values, field: value}) == {field: [lo, hi]}


def test_wrong_profile_fails_closed(monkeypatch):
    refit = json.loads(Path("evidence/refit.json").read_text())
    assert refit["input_sha256"] == api.SUPPORT["input_sha256"]
    assert refit["counts"]["train"] == api.SUPPORT["eligible_rows"]
    monkeypatch.setitem(api.SUPPORT, "eligible_rows", 0)
    with pytest.raises(ValueError, match="profile"):
        api.load_model()
