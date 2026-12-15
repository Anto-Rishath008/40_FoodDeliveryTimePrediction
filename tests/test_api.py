"""HTTP tests use deterministic doubles and exercise the real feature path."""
import hashlib
import json
import logging

from fastapi.testclient import TestClient
import numpy as np
import pandas as pd
import pytest

import api
from features import matrix

SHA = "a" * 40
VERSION = "b" * 64
MINIMAL = dict(accepted_at="2025-04-28T00:00:00+05:30", zone=2, merchant_id=225, distance_km=5.1)
FULL = dict(MINIMAL, prep_minutes=14, weather="dry", traffic="heavy",
            rating=4.6, vehicle="motorbike", active_orders=1)
ZONE = dict(arrivals_15=2, arrivals_60=3, recent_prep=15., busy_share=.5)
MERCHANT = dict(usual_prep=13., merchant_volume=9)


class Reader:
    def __init__(self):
        self.closed = False
        self.calls = []
        self.zone = ZONE.copy()
        self.merchant = MERCHANT.copy()
        self.clock = {"complete_before": api.REPLAY_END}

    def transaction(self):
        return self

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def execute(self, sql, params=None):
        self.calls.append((sql, params))
        self.row = self.merchant if sql == api.LOOKUPS[1] else self.zone
        if "SELECT complete_before" in sql:
            self.row = self.clock
        return self

    def fetchone(self):
        return self.row


class Tree:
    def predict(self, frame):
        self.frame = frame
        return np.full(len(frame), 35.4)


@pytest.fixture
def service(monkeypatch):
    reader = Reader()
    tree = Tree()
    columns = matrix(pd.DataFrame([{**FULL, **ZONE, **MERCHANT}])).columns.tolist()
    bundle = dict(tree=tree, features="all", columns=columns)
    monkeypatch.setenv("COMMIT_SHA", SHA)
    monkeypatch.setattr(api, "load_model", lambda: (bundle, VERSION))
    monkeypatch.setattr(api.psycopg, "connect", lambda **kwargs: reader)
    with TestClient(api.app) as client:
        yield client, reader, tree


def test_live_parity_and_logging(service, caplog):
    client, reader, tree = service
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/version").json() == dict(commit_sha=SHA, model_version=VERSION)
    assert "/predict" in client.get("/openapi.json").json()["paths"]
    reader.calls.clear()
    with caplog.at_level(logging.INFO, logger="uvicorn.error"):
        response = client.post("/predict", json=FULL)
    assert response.status_code == 200
    assert response.json() == dict(predicted_delivery_minutes=35.4, model_version=VERSION, warnings=[],
                                   outside_fit_range={},
                                   history=dict(**ZONE, **MERCHANT, complete_before=api.REPLAY_END.isoformat()))
    assert "minutes=35.40" in caplog.text and "merchant_id" not in caplog.text
    assert "REPEATABLE READ, READ ONLY" in reader.calls[0][0]
    assert any("search_path TO pg_catalog, serving, pg_temp" in query for query, _ in reader.calls)
    assert [sql for sql, _ in reader.calls[-2:]] == api.LOOKUPS
    for _, params in reader.calls[-2:]:
        assert params == dict(at=api.CUTOFF, zone=2, merchant_id=225)
    expected = matrix(pd.DataFrame([{**FULL, **ZONE, **MERCHANT, "accepted_at": api.CUTOFF}]))
    pd.testing.assert_frame_equal(tree.frame, expected, check_dtype=False, check_exact=True)
    assert response.json() == client.post("/predict", json=FULL).json()


def test_quote_and_history_outliers_reach_tree_unchanged(service):
    client, reader, tree = service
    reader.zone.update(arrivals_15=52, arrivals_60=160)
    result = client.post("/predict", json=dict(FULL, distance_km=100, prep_minutes=1)).json()
    assert result["warnings"] == ["outside_fit_range"]
    assert result["outside_fit_range"] == {"distance_km": [.43, 28.74], "prep_minutes": [4, 42.9],
                                           "arrivals_15": [0, 51], "arrivals_60": [0, 159]}
    assert tree.frame.iloc[0][list(result["outside_fit_range"])].to_list() == [100, 1, 52, 160]
    assert result["predicted_delivery_minutes"] == 35.4


def test_cold_start_and_stale_data(service):
    client, reader, tree = service
    reader.zone.update(arrivals_15=0, arrivals_60=0, recent_prep=None, busy_share=None)
    reader.merchant.update(usual_prep=None, merchant_volume=0)
    response = client.post("/predict", json=dict(MINIMAL, accepted_at="2025-06-01T01:00:00Z"))
    assert response.status_code == 200
    assert response.json()["warnings"] == ["stale_history", "missing_snapshots", "cold_zone", "cold_merchant"]
    assert tree.frame.usual_prep.isna().all() and tree.frame.rating.isna().all()
    replay = client.post("/predict", json=dict(FULL, accepted_at="2025-01-07T00:00:00Z"))
    assert "historical_replay" in replay.json()["warnings"]


@pytest.mark.parametrize("at,expected", [
    ("2025-05-11T18:29:59Z", []), ("2025-05-11T18:30:00Z", ["festival_shift"]),
    ("2025-05-18T18:30:00Z", []), ("2025-05-25T18:30:00Z", ["outside_evaluation"]),
    ("2025-05-25T18:30:00.000001Z", ["stale_history"]),
    ("2025-01-06T00:00:00Z", ["historical_replay", "incomplete_lookback"]),
])
def test_status_boundaries(service, at, expected):
    client, _, _ = service
    assert client.post("/predict", json=dict(FULL, accepted_at=at)).json()["warnings"] == expected


def test_incomplete_publication(service):
    client, reader, _ = service
    reader.clock = {"complete_before": api.CUTOFF}
    assert client.get("/health").status_code == client.post("/predict", json=FULL).status_code == 503


def test_local_scenarios_change_one_field(service):
    client, reader, tree = service
    tree.predict = lambda x: (x.distance_km + 2*x.prep_minutes + 3*x.active_orders).to_numpy()
    result = client.post("/predict?explain=true", json=FULL).json()
    assert result["predicted_delivery_minutes"] == client.post("/predict", json=FULL).json()["predicted_delivery_minutes"]
    assert [d["field"] for d in result["scenarios"]] == ["distance_km", "prep_minutes", "active_orders"]
    assert [d["value"] for d in result["scenarios"]] == [4.1, 9, 0]
    assert type(result["scenarios"][-1]["value"]) is int
    for scenario in result["scenarios"]:
        assert client.post("/predict", json={**FULL, scenario["field"]: scenario["value"]}).status_code == 200
    assert [d["change_minutes"] for d in result["scenarios"]] == pytest.approx([-1,-10,-3])
    for changes in (dict(distance_km=100), dict(accepted_at="2025-06-01T00:00:00Z"),
                    dict(distance_km=.44, active_orders=0, prep_minutes=4)):
        assert client.post("/predict?explain=true", json={**FULL, **changes}).json()["scenarios"] == []


@pytest.mark.parametrize("at", ["2025-01-03T18:29:59.999999Z", "2025-01-03T18:30:00Z",
                                "2025-05-13T12:00:00+05:30", "2025-05-11T21:00:00+05:30"])
def test_scalar_agrees_with_frozen_matrix(at):
    rows = [dict(x, accepted_at=pd.Timestamp(at)) for x in
            ({**FULL, **ZONE, **MERCHANT}, {**FULL, **ZONE, **MERCHANT, "traffic": None,
             "rating": None, "active_orders": None, "vehicle": None, "usual_prep": None, "zone": 11})]
    got = pd.DataFrame([api.encode(row) for row in rows], dtype=float)
    pd.testing.assert_frame_equal(got, matrix(pd.DataFrame(rows)), check_dtype=False, check_exact=True)


def test_size_limit_and_field_redaction(service):
    client, reader, _ = service
    for body in (b"x"*16385, iter([b" "*8192, b"x"*8193])):
        assert client.post("/predict", content=body, headers={"content-type":"application/json"}).status_code == 413
    bad = client.post("/predict", json=dict(FULL, confidential_field="private-value"))
    assert bad.status_code == 422 and "confidential_field" not in bad.text and "private-value" not in bad.text
    assert not reader.calls


def test_nonfinite_output_fails_closed_then_recovers(service, monkeypatch):
    client, _, tree = service
    with monkeypatch.context() as patch:
        patch.setattr(tree, "predict", lambda x: np.array([np.nan]))
        assert client.post("/predict", json=FULL).status_code == 503
    assert client.post("/predict", json=FULL).status_code == 200


def test_review_page_uses_aggregate_evidence(service):
    client, _, _ = service
    assert "/ui/app.js" in client.get("/").text
    for asset in ("app.js", "style.css"):
        assert client.get("/ui/" + asset).status_code == 200
    report = client.get("/evaluation").json()
    assert report["festival"] == [14, 21]
    assert len(report["score"]["daily"]) == 28
    assert report["score"]["overall"]["n"] == 136000
    for case in client.get("/ui/cases.json").json():
        assert client.post("/predict", json=case["quote"]).status_code == 200


@pytest.mark.parametrize("bad", [
    {"zone": 12}, {"zone": False}, {"merchant_id": "7; DROP TABLE orders"},
    {"distance_km": 0}, {"distance_km": -1}, {"distance_km": 1.001}, {"prep_minutes": 241},
    {"weather": "fog"}, {"accepted_at": "2025-01-07T00:00:00"}, {"accepted_at": 123456789},
    {"vehicle": "car"}, {"rating": 4.6}, {"delivery_minutes": 50},
])
def test_validation_precedes_db(service, bad):
    client, reader, _ = service
    response = client.post("/predict", json={**MINIMAL, **bad})
    assert response.status_code == 422 and response.json()["detail"]
    assert not reader.calls


def test_dependency_failure_is_sanitized(service, monkeypatch):
    client, _, _ = service

    def unavailable(**kwargs):
        raise api.psycopg.OperationalError("do not echo this")

    monkeypatch.setattr(api.psycopg, "connect", unavailable)
    for response in (client.get("/health"), client.post("/predict", json=FULL)):
        assert response.status_code == 503 and "do not echo" not in response.text


def test_model_fails_closed(tmp_path, monkeypatch):
    payload = tmp_path / "bundle.pkl"
    receipt = tmp_path / "refit.json"
    metadata = json.loads(api.RECEIPT.read_text())
    receipt.write_text(json.dumps({**metadata, "sha256": hashlib.sha256(b"original").hexdigest()}))
    payload.write_bytes(b"tampered")
    monkeypatch.setenv("COMMIT_SHA", SHA)
    monkeypatch.setattr(api, "BUNDLE", payload)
    monkeypatch.setattr(api, "RECEIPT", receipt)
    with pytest.raises(ValueError, match="digest"):
        api.load_model()
    with TestClient(api.app) as client:
        assert client.get("/version").status_code == 503
        assert client.get("/health").status_code == 503
        assert client.post("/predict", json=FULL).status_code == 503


def test_reuse_discard_and_reconnect(service, monkeypatch):
    client, first, _ = service
    assert client.get("/health").is_success
    assert api.app.state.slots.qsize() == 8
    created = []

    def connect(**kwargs):
        assert kwargs["autocommit"]
        created.append(Reader())
        return created[-1]

    monkeypatch.setattr(api.psycopg, "connect", connect)
    assert client.get("/health").is_success and not created

    def disconnect(*args):
        raise api.psycopg.OperationalError("lost connection")

    monkeypatch.setattr(first, "execute", disconnect)
    response = client.post("/predict", json=FULL)
    assert response.status_code == 503 and "lost connection" not in response.text
    assert first.closed and api.app.state.slots.qsize() == 8
    assert client.post("/predict", json=FULL).is_success and len(created) == 1
    assert client.get("/health").is_success and len(created) == 1
