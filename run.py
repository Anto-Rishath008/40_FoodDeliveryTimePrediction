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
REFERENCE = "7d1085604ca02bcfa475c73d7d92720773ac4cd1"
MILESTONES = (
    (SEAL_COMMIT, ("seal.json",)),
    ("d48944a584b3555e7bee2ca8c374323d252e8b92", ("estimator/choice.json",)),
    ("02b43b0fd5d00b890d3ade84505ff8ae28e827a1", ("evidence/freeze.json", "evidence/refit.json")),
    ("3c247ce18e1819a19fa51d14145581a5607fb59d", ("predictions.csv", "evidence/receipt.json")),
    ("f53bccfc5d74e67fd204061b7219544bcea50058", ("evidence/score.json", "evidence/judge.json")),
    (REFERENCE, ("evidence", "evaluation", "estimator", "synth", "docs/protocol.md", "docs/selection.md")),
)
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
    for folder in ("population", "export", "models", "features", "predicted", "results", "serving"):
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
    original = Path("estimator/choice.json" if stage == "compare" else f"evidence/{stage}.json")
    rerun = WORK / "models" / f"{stage}.json"
    if reproducible_fields(original) != reproducible_fields(rerun):
        raise RuntimeError(f"Development evidence drift in {stage}")
    print("Matched development evidence", stage)


def reproducible_fields(path):
    """Only wall times and peak memory may vary across reference reruns."""
    result = json.loads(path.read_text())
    result.pop("elapsed_s", None)
    result.pop("peak_mib", None)
    for experiment in result.get("runs", {}).values():
        experiment.pop("seconds", None)
    return result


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


def audit():
    """Compare committed evidence to historical Git objects, including the manifest itself."""
    guard()
    for i, (commit, paths) in enumerate(MILESTONES):
        successor = MILESTONES[i + 1][0] if i + 1 < len(MILESTONES) else "HEAD"
        git("merge-base", "--is-ancestor", commit, successor)
        if git("diff", "--name-only", commit, "HEAD", "--", *paths) or git("status", "--porcelain", "--", *paths):
            raise RuntimeError(f"Evidence changed since {commit[:7]} in {paths}")
    frozen(require_bundle=False)
    receipt = json.loads(Path("evidence/receipt.json").read_text())
    refit = json.loads(Path("evidence/refit.json").read_text())
    if (digest("predictions.csv") != receipt["predictions.csv"] or receipt["bundle"] != refit["sha256"]
            or refit["choice_sha256"] != digest("estimator/choice.json")):
        raise RuntimeError("Broken prediction or model receipt")
    print("Verified ancestry, selection, freeze, predictions and reports through", REFERENCE[:7])
    print("Model", receipt["bundle"], "CSV", receipt["predictions.csv"])


def compare_report(name):
    path = WORK / "results" / name
    if digest(path) != digest(Path("evidence") / name):
        raise RuntimeError(f"{name} differs from the original evaluation")
    print("Exact evaluation match", name, digest(path))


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
    check_score(full_score=True)


def check_score(full_score=False):
    frozen(require_bundle=False)
    committed("evidence/receipt.json", "predictions.csv")
    job("judge")
    compare_report("judge.json")
    scored = WORK / "results/score.json"
    if full_score:
        compare_report("score.json")
        metrics = json.loads(scored.read_text())
        check = json.loads((WORK / "results/judge.json").read_text())
        for section, values in check.items():
            for key, expected in values.items():
                if abs(metrics[section][key] - expected) > 1e-9:
                    raise RuntimeError(f"Independent score mismatch {section}/{key}")


def serve():
    frozen()
    committed("api.py", "compose.yaml", "Dockerfile", ".dockerignore", "smoke.py", "example.json",
              "warehouse/live_merchant.sql", "warehouse/live_zone.sql", "review/parity.py",
              "ui/index.html", "ui/style.css", "ui/app.js", "ui/cases.json", "review/support.json")
    compose("up", "-d", "--build", "--wait", "api")
    compose("exec", "-T", "api", "python", "/app/smoke.py")


def check_encoding():
    committed("review/encoding.py")
    compose("run", "--rm", "--no-deps", "-T",
            "-v", f"{ROOT / 'review/encoding.py'}:/app/encoding.py:ro",
            "-v", f"{WORK / 'features/replay.csv'}:/snapshot.csv:ro",
            "api", "python", "encoding.py", json.loads(Path("evidence/receipt.json").read_text())["replay"])


def check_http():
    from review.parity import compare
    port = published_port()
    checked, matched = compare(f"http://127.0.0.1:{port}", os.environ["COMMIT_SHA"])
    if checked != 112 or matched != checked:
        raise RuntimeError("Serving estimates differ from predictions")


def published_port():
    binding = subprocess.check_output(
        ["docker", "compose", "-p", PROJECT, "port", "api", "8000"], text=True)
    return int(binding.strip().rsplit(":", 1)[1])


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
        job("publication", "python", "warehouse/serve_history.py", "verify" if testing else "install")
        serve()
        if testing:
            check_encoding()
            check_http()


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
        job("publication", "python", "warehouse/serve_history.py", "reset")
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
    elif task == "ingest":
        if len(sys.argv) != 3:
            raise SystemExit("Use python run.py ingest path/to/batch.json")
        with open(sys.argv[2], "rb") as source:
            payload = source.read(4_000_001)
        if len(payload) > 4_000_000:
            raise SystemExit("Batch larger than 4 MB")
        subprocess.run(["docker", "compose", "-p", PROJECT, "run", "--rm", "--no-deps", "-T",
                        "publication", "python", "warehouse/ingest.py"], input=payload, check=True)
    elif task == "parity":
        check_http()
    elif task == "predict":
        replay()
    elif task == "score":
        score()
    elif task == "stop":
        compose("down")
    else:
        raise SystemExit("Unknown task")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "start"
    if command != "stop":
        audit()
    if command != "audit":
        main(command)
