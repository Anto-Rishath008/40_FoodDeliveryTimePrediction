"""Offline inference. No protected label source or database access."""
import hashlib
import json
from pathlib import Path
import pickle
import sys

import pandas as pd

from contract import align, COMPARATORS, digest, ETA, ID, snapshots

sys.path.insert(0, "estimator")
from refit import predict_all  # noqa: E402


def predict():
    frame, _ = snapshots()
    frozen = json.loads(Path("evidence/refit.json").read_text())
    payload = Path("/models/bundle.pkl").read_bytes()
    if hashlib.sha256(payload).hexdigest() != frozen["sha256"] or Path("/protected").exists():
        raise ValueError("Unverified model or unexpected label mount")
    values = predict_all(pickle.loads(payload), frame)
    output = Path("/output")
    for name, columns in [("predictions.csv", {ETA: values.pop("selected")}), ("baselines.csv", values)]:
        result = pd.DataFrame({ID: frame[ID], **columns})
        result.to_csv(output / name, index=False, float_format="%.6f", lineterminator="\n")
        align(pd.read_csv(output / name), frame[ID], [ETA] if name == "predictions.csv" else COMPARATORS)
    receipt = {name: digest(output / name) for name in ("predictions.csv", "baselines.csv")}
    receipt.update(rows=len(frame), bundle=frozen["sha256"], replay=digest("/features/replay.csv"))
    print(receipt)
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")


if __name__ == "__main__":
    predict()
