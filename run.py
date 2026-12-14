"""Host control plane. Python standard library only. Run from a full Git clone."""
import hashlib
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
WORK = ROOT / ".work"
SEAL_COMMIT = "9f4adf9e17477179abf846eaeb55bbe0174cc6e3"
PROJECT = "eta" + hashlib.sha256(str(ROOT).encode()).hexdigest()[:10]
IMAGE = f"{PROJECT}:local"
os.environ["ETA_IMAGE"] = IMAGE


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def digest(path):
    checksum = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            checksum.update(block)
    return checksum.hexdigest()


def guard():
    git("merge-base", "--is-ancestor", SEAL_COMMIT, "HEAD")
    expected = json.loads(git("show", f"{SEAL_COMMIT}:seal.json"))
    if git("diff", "--name-only", SEAL_COMMIT, "--", "seal.json", *expected["source"]):
        raise RuntimeError("Sealed files changed")
    if json.loads(Path("seal.json").read_text()) != expected:
        raise RuntimeError("Manifest mismatch")
    for name, fingerprint in expected["source"].items():
        if digest(name) != fingerprint:
            raise RuntimeError(f"Seal drift in {name}")
    os.environ["COMMIT_SHA"] = git("rev-parse", "HEAD")


def setup():
    for folder in ("population", "export", "models", "features", "predicted", "results"):
        path = WORK / folder
        path.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            path.chmod(0o777)  # only under the private workspace
    if os.name != "nt":
        WORK.chmod(0o700)
    if not Path(".env").exists():
        with open(".env", "x", opener=lambda p, flags: os.open(p, flags, 0o600)) as file:
            for key in ("POSTGRES_PASSWORD", "READER_PASSWORD"):
                print(key, "=", secrets.token_hex(24), sep="", file=file)


def compose(*args):
    subprocess.run(["docker", "compose", "-p", PROJECT, *args], check=True)


def job(name, *args):
    compose("run", "--rm", "--no-deps", "-T", name, *args)


def db(task):
    job("warehouse", "python", "warehouse/manage.py", task)


def fit(stage):
    guard()
    if digest(WORK / "population/manifest.json") != digest("seal.json"):
        raise RuntimeError("Wrong population")
    job("fit", "python", "estimator/train.py", stage)


def committed(*names):
    for name in names:
        if not Path(name).is_file() or not git("ls-files", "--error-unmatch", name):
            raise RuntimeError(f"Missing tracked file {name}")
    if git("status", "--porcelain", "--", *names):
        raise RuntimeError("Commit verified files before release")


def frozen(require_bundle=True):
    committed("evidence/freeze.json")
    freeze = json.loads(Path("evidence/freeze.json").read_text())
    committed(*freeze)
    for name, sha in freeze.items():
        if digest(name) != sha:
            raise RuntimeError(f"Unapproved change to frozen file {name}")
    if require_bundle and digest(WORK / "models/bundle.pkl") != json.loads(Path("evidence/refit.json").read_text())["sha256"]:
        raise RuntimeError("Refit mismatch. Use the pinned image and verify the development export")


def replay():
    frozen()
    job("replay")
    job("predict")
    if Path("evidence/receipt.json").exists():
        if digest("evidence/receipt.json") != digest(WORK / "predicted/receipt.json"):
            raise RuntimeError("Replay differs from frozen receipt")


def score():
    frozen()
    committed("evidence/receipt.json", "predictions.csv")
    hashes = json.loads(Path("evidence/receipt.json").read_text())
    if (digest("predictions.csv") != hashes["predictions.csv"]
            or digest("evidence/receipt.json") != digest(WORK / "predicted/receipt.json")):
        raise RuntimeError("Predictions differ from the committed receipt")
    job("score")
    check_score()


def check_score():
    frozen(require_bundle=False)
    committed("evidence/receipt.json", "predictions.csv")
    job("judge")
    scored = WORK / "results/score.json"
    if scored.exists():
        metrics = json.loads(scored.read_text())
        check = json.loads((WORK / "results/judge.json").read_text())
        for section, values in check.items():
            for key, expected in values.items():
                if abs(metrics[section][key] - expected) > 1e-9:
                    raise RuntimeError(f"Independent score mismatch {section}/{key}")


def serve():
    frozen()
    committed("api.py", "compose.yaml", "Dockerfile", ".dockerignore", "smoke.py", "example.json",
              "warehouse/live_merchant.sql", "warehouse/live_zone.sql")
    compose("up", "-d", "--build", "--wait", "api")
    compose("exec", "-T", "api", "python", "/app/smoke.py")


def full(task):
    # A clean checkout needs only Python, Git and Docker Compose on the host.
    main("build")
    main("tests")
    if task == "test":
        return
    compose("stop", "api")
    main("generate")
    main("load")
    if task == "research":
        fit("inspect")
        fit("baseline")
        db("features")
        fit("compare")
        rerun = json.loads((WORK / "models/compare.json").read_text())
        if rerun["selected"] != json.loads(Path("estimator/choice.json").read_text())["selected"]:
            raise RuntimeError("Selection did not replicate")
        db("final")
        fit("confirm")
    testing = task in ("verify", "research")
    db("bench" if testing else "migrate")
    job("warehouse", "python", "warehouse/pressure.py", "bench" if testing else "install")
    db("final")
    fit("refit")
    frozen()
    if task in ("verify", "research", "evaluate"):
        replay()
        score()
        if testing:
            main("partitions")
    if task != "evaluate":
        serve()


def main(task):
    guard()
    setup()
    if task in ("start", "test", "verify", "evaluate", "research"):
        full(task)
    elif task == "judge":
        frozen(require_bundle=False)
        committed("evidence/receipt.json", "predictions.csv")
        main("build")
        main("generate")
        check_score()
    elif task == "build":
        subprocess.run(["docker", "build", "--target", "runtime", "-t", IMAGE, "."], check=True)
    elif task == "load":
        compose("up", "-d", "--wait", "db")
        db("load")
    elif task == "generate":
        job("generate")
        job("generate", "python", "synth/audit.py", "/output")
    elif task in ("inspect", "baseline", "compare"):
        fit(task)
    elif task in ("confirm", "refit"):
        if git("status", "--porcelain", "--", "estimator/choice.json") or not git(
                "ls-files", "--error-unmatch", "estimator/choice.json"):
            raise RuntimeError("Commit the selection before unlocking confirmation")
        db("final")
        fit(task)
    elif task in ("features", "check", "migrate", "bench"):
        db(task)
    elif task == "partitions":
        committed("evidence/receipt.json", "predictions.csv")
        job("replay", "python", "warehouse/partition_bench.py")
    elif task == "monitor":
        job("warehouse", "python", "warehouse/pressure.py", "bench")
    elif task == "tests":
        job("tests")
    elif task == "api":
        serve()
    elif task == "predict":
        replay()
    elif task == "score":
        score()
    elif task == "stop":
        compose("down")
    else:
        raise SystemExit("Unknown task")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "start")
