"""Black-box probes from inside the service container."""
import json
import math
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE = "http://127.0.0.1:8000"


def request(path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    with urlopen(Request(BASE + path, data=body, headers={"Content-Type": "application/json"}), timeout=10) as r:
        return json.load(r)


if __name__ == "__main__":
    with urlopen(BASE + "/", timeout=10) as page:
        assert b"/ui/app.js" in page.read()
    assert request("/evaluation")["score"]["overall"]["n"] == 136000
    for case in request("/ui/cases.json"):
        prediction = request("/predict", case["quote"])
        details = request("/predict?explain=true", case["quote"])
        assert details["predicted_delivery_minutes"] == prediction["predicted_delivery_minutes"]
        assert details["scenarios"]
        for scenario in details["scenarios"]:
            separate = request("/predict", {**case["quote"], scenario["field"]: scenario["value"]})
            assert math.isclose(separate["predicted_delivery_minutes"],
                                prediction["predicted_delivery_minutes"] + scenario["change_minutes"])
        assert "stale_history" not in prediction["warnings"]
        assert "complete_before" in prediction["history"]
    assert request("/health")["status"] == "ok"
    assert "/predict" in request("/openapi.json")["paths"]
    version = request("/version")
    assert version["commit_sha"] == os.environ["COMMIT_SHA"]
    assert version["model_version"] == json.loads(Path("evidence/refit.json").read_text())["sha256"]
    example = json.loads(Path("example.json").read_text())
    value = request("/predict", example)
    assert value == request("/predict", example)
    minutes = value["predicted_delivery_minutes"]
    assert math.isfinite(minutes) and minutes > 0
    assert not value["outside_fit_range"]
    extreme = request("/predict", {**example, "distance_km": 100, "active_orders": 10})
    assert "outside_fit_range" in extreme["warnings"]
    assert extreme["outside_fit_range"] == {"distance_km": [.43, 28.74], "active_orders": [0, 4]}
    try:
        request("/predict", {**example, "distance_km": -1})
    except HTTPError as e:
        assert e.code == 422
    else:
        raise RuntimeError("Invalid quote accepted")
    print("Serving", version, value)
