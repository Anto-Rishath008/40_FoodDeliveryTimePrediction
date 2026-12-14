"""Batch append accepts only strictly typed, outcome-free snapshots."""
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from warehouse.ingest import Batch


def batch():
    return json.loads(Path("review/batch.json").read_text())


def test_batch_contract():
    valid = batch()
    assert len(Batch.model_validate_json(json.dumps(valid)).events) == 2
    valid["events"].append(valid["events"][0])
    with pytest.raises(ValidationError):
        Batch.model_validate_json(json.dumps(valid))


@pytest.mark.parametrize("invalid", [
    {"order_id": 0}, {"zone": 12}, {"zone": True}, {"delivery_minutes": 30},
    {"accepted_at": "2025-05-26T00:15:00+05:30"}, {"accepted_at": "2025-05-26T00:00:00"},
    {"traffic": "blocked"}, {"prep_minutes": 1.003}, {"merchant_id": -1},
])
def test_bad_event(invalid):
    value = batch()
    value["events"][0].update(invalid)
    with pytest.raises(ValidationError):
        Batch.model_validate_json(json.dumps(value))
