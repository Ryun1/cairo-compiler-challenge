"""Read-only comparison of direct returns using the same fixtures and host."""

import json
import tempfile
from pathlib import Path

import record
from record import WORK, compile_one, digest, host, link, revision

PRIOR = "c06331688d5c1b677c9b4969c330dbb34461ab03"
NEW = "d0e29dc13a82bcde374699418b70b1f62e36e7a5"
TREES = {"A": WORK / "spectrum", "B": WORK / "signedtail"}
OUTPUT = record.HERE / "tail.json"


def pins():
    result = {}
    for arm, tree in TREES.items():
        info = revision(tree)
        if info["commit"] != (PRIOR if arm == "A" else NEW):
            raise ValueError("revision drift")
        for tool in ("cairo-compile", "sierra-compile"):
            info[tool] = digest(tree / "target/release" / tool)
        result[arm] = info
    return result


def inputs():
    return {**record.inputs(), "tail.py": digest(record.HERE / "tail.py")}


def capture():
    data = {
        "machine": host(),
        "sources": record.sources(),
        "inputs": inputs(),
        "revisions": pins(),
        "programs": {},
        "samples": [],
    }
    record.TEMP.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=record.TEMP) as tmp:
        path = Path(tmp)
        data["libraries"] = {arm: link(tree, path / arm) for arm, tree in TREES.items()}
        for arm in "ABBA":
            group = {
                name: compile_one(TREES[arm], path / arm, path, name, code)
                for name, code in data["sources"].items()
            }
            if data["programs"].setdefault(arm, group) != group:
                raise ValueError("unstable program")
            row = record.report(arm, group)
            print(*row, flush=True)
            data["samples"].append(row)
    if data["revisions"] != pins():
        raise ValueError("tools changed")
    return data


if __name__ == "__main__":
    if OUTPUT.exists():
        raise ValueError("fresh file required")
    data = capture()
    with OUTPUT.open("x") as out:
        json.dump(data, out, sort_keys=True, indent=0, separators=(",", ":"))
        out.write("\n")
