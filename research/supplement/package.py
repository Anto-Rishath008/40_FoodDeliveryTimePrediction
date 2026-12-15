"""Export an allowlisted, self-contained reviewer ZIP from the committed audit tree."""
from pathlib import Path
import hashlib
import json
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT/"artifacts"/"Team40-ETA-Research.zip"
ALLOWED = ["requirements.txt","protocol.json","api.py","review/support.json","estimator/choice.json",
           "estimator/features.py","estimator/trees.py","estimator/refit.py","warehouse/live_zone.sql",
           "warehouse/live_merchant.sql","synth/generate.py","synth/split.py"]


def git(*args):
    return subprocess.check_output(["git",*args],cwd=ROOT)


def export():
    commit = git("rev-parse","HEAD").decode().strip()
    assert not git("status","--porcelain","--untracked-files=all")
    names = git("ls-tree","-r","--name-only",commit,"--","research").decode().splitlines()
    assert names and all(n.startswith("research/") and n.endswith((".md",".py",".json",".sql")) for n in names)
    data = {n:git("show",commit+":"+n) for n in ALLOWED+names}
    data["ui/"] = b""
    data["README.md"] = (b"# Team 40 | Supplementary research only\n\n"
        b"Start with [the independent review](research/supplement/REVIEW.md). "
        b"Run `python research/supplement/verify.py` here for an offline check. "
        b"This package includes no official scores, model weights, predictions or evaluation rows.\n")
    manifest = {"source":commit,"sha256":{k:hashlib.sha256(v).hexdigest() for k,v in data.items() if v}}
    data["MANIFEST.json"] = json.dumps(manifest,indent=2).encode()
    DEST.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(DEST,"w") as z:
        for name,content in sorted(data.items()):
            z.writestr(zipfile.ZipInfo(name),content,compress_type=zipfile.ZIP_DEFLATED)
    print(DEST,DEST.stat().st_size,hashlib.sha256(DEST.read_bytes()).hexdigest())


if __name__=="__main__":
    export()
