"""Interleaved release captures using the pinned ABI and both backend entry points."""

import hashlib
import json
import sys
import tempfile
from pathlib import Path

from cases import examples

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "translation"))
from capture import WORK, compile_one, digest, host, link, revision

TEMP = WORK / "shortcheckrun"
PRIOR = "50cf47d0d31d64ff3283dbb06cdf17e0cd182866"
NEW = "959ac5e483370479c14294e9f324c02d93bff2ac"
TREES = {"A": WORK / "signed", "B": WORK / "shorter"}
FILES = (
    "record.py",
    "cases.py",
    "../differencecheck/examples.py",
    "../translation/assemble.rs",
    "../translation/capture.py",
    "../flow/measure.py",
)


def sources():
    return {name: ex.source() for name, ex in examples().items()}


def pins():
    out = {}
    for arm, tree in TREES.items():
        info = revision(tree)
        if info["commit"] != (PRIOR if arm == "A" else NEW):
            raise ValueError("revision drift")
        for tool in ("cairo-compile", "sierra-compile"):
            info[tool] = digest(tree / "target/release" / tool)
        out[arm] = info
    return out


def inputs():
    return {f: digest(HERE / f) for f in FILES}


def report(arm, group):
    payload = json.dumps(group, sort_keys=True).encode()
    return [arm, hashlib.sha256(payload).hexdigest()]


def capture():
    TEMP.mkdir(parents=True, exist_ok=True)
    result = {
        "machine": host(),
        "sources": sources(),
        "inputs": inputs(),
        "revisions": pins(),
        "programs": {},
        "samples": [],
    }
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        path = Path(tmp)
        result["libraries"] = {
            arm: link(tree, path / arm) for arm, tree in TREES.items()
        }
        for arm in "ABBA":
            group = {
                name: compile_one(TREES[arm], path / arm, path, name, code)
                for name, code in result["sources"].items()
            }
            if result["programs"].setdefault(arm, group) != group:
                raise ValueError("unstable program")
            row = report(arm, group)
            print(*row, flush=True)
            result["samples"].append(row)
    if pins() != result["revisions"]:
        raise ValueError("tools changed")
    return result


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    if dest.exists():
        raise ValueError("fresh output required")
    data = capture()
    with dest.open("x") as fp:
        json.dump(data, fp, sort_keys=True, indent=0, separators=(",", ":"))
        fp.write("\n")
