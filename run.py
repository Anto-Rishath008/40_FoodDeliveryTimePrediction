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
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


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
    for folder in ("population", "export", "models"):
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


def main(task):
    guard()
    setup()
    if task == "build":
        subprocess.run(["docker", "build", "-t", IMAGE, "."], check=True)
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
    elif task in ("features", "check"):
        db(task)
    elif task == "stop":
        compose("down")
    else:
        raise SystemExit("Unknown task")


if __name__ == "__main__":
    main(sys.argv[1])
