"""Full replay from a clone. Host requires only Python 3.10+, Git and Docker."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run  # noqa: E402

HERE = ROOT / "reliability"
WORK = ROOT / ".work/reliability"
BASE = "efd643d61556c230efb3582f825576060fddab86"
LIB = ["research/" + name + ".py" for name in ("data", "context", "pressure", "additive")]


def isolated(stage, sources, output):
    args = [
        "docker",
        "run",
        "--rm",
        "--read-only",
        "--network=none",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user=10001",
        "--tmpfs=/tmp",
    ]
    for src, dest in sources:
        if not src.exists():
            raise FileNotFoundError(src)
        args.extend(["-v", f"{src}:{dest}:ro"])
    subprocess.run([*args, "-v", f"{output}:/out", run.IMAGE, "python", "trial.py", stage], check=True)


def locked(name):
    rel = "reliability/" + name
    run.committed(rel)
    if run.digest(HERE / name) != run.digest(WORK / name):
        raise ValueError(f"Reproduction drift in {name}")
    print("Matched", name, run.digest(HERE / name), flush=True)


def main(task):
    run.audit()
    run.git("diff", "--exit-code", "--quiet", BASE, "--", *LIB, "research/predictions.lock.json")
    run.committed("reliability/trial.py", "reliability/replay.py", "reliability/PROTOCOL.md")
    for folder in ("available", "hidden", "pred", "reports"):
        dest = WORK / folder
        dest.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            dest.chmod(0o777)
    if os.name != "nt":
        WORK.parent.chmod(0o700)
        WORK.chmod(0o777)
    sources = [
        (HERE / "trial.py", "/app/trial.py"),
        (ROOT / "protocol.json", "/app/protocol.json"),
        (ROOT / "estimator", "/app/estimator"),
        (ROOT / LIB[0], "/app/" + LIB[0]),
    ]
    run.main("build")
    if task in ("seal", "replay"):
        isolated(
            "seal",
            sources
            + [
                (ROOT / "synth", "/app/synth"),
                (ROOT / "research/predictions.lock.json", "/app/previous.json"),
            ],
            WORK,
        )
        if task == "seal":
            return
    locked("inputs.json")
    sources += [(WORK / "available", "/available"), (HERE / "inputs.json", "/app/inputs.json")]
    if task in ("predict", "replay"):
        for i in ("1", "2", "3"):
            isolated(i, sources + [(ROOT / k, "/app/" + k) for k in LIB[1:]], WORK / "pred")
        hashes = [run.digest(WORK / "pred" / f"{i}.csv") for i in (1, 2, 3)]
        (WORK / "forecasts.json").write_text(json.dumps(hashes, indent=2) + "\n", newline="\n")
        if task == "predict":
            return
    locked("forecasts.json")
    isolated(
        "score",
        sources
        + [
            (WORK / "hidden", "/hidden"),
            (WORK / "pred", "/pred"),
            (HERE / "forecasts.json", "/app/forecasts.json"),
        ],
        WORK / "reports",
    )
    result = WORK / "reports/results.json"
    if task == "replay":
        if run.digest(HERE / "results.json") != run.digest(result):
            raise ValueError("Score reproduction drift")
        print(
            "All sealed inputs, forecasts and statistics match",
            hashlib.sha256(result.read_bytes()).hexdigest(),
        )


if __name__ == "__main__":
    task = sys.argv[1] if len(sys.argv) == 2 else "replay"
    if task not in ("seal", "predict", "score", "replay"):
        raise SystemExit("Unknown stage")
    main(task)
