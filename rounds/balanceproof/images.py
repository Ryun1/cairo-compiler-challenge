"""Capture the original and optimized whole functions using release tools."""

import gzip
import json
import sys
import tempfile
from pathlib import Path

from inputs import HERE, sources

sys.path.insert(1, str(HERE.parent / "translation"))
import capture as compiler

PINS = {
    "zenith": "077c9d25b74e223da48ee043f0045641bb8dd9e6",
    "balanceplan": "97b23ccf0d2e194fb9db4015ea9f6df60b5d02b7",
    "balanceform": "d1e8c021da4212f01f855c4bcda151f185a98dd3",
}
FILES = (
    "images.py",
    "inputs.py",
    "../balanceplan/fixtures.py",
    "../translation/assemble.rs",
    "../translation/capture.py",
)
CAPTURE = HERE / "images.json.gz"
CACHE = compiler.WORK / "balanceproofrun"


def revisions():
    out = {}
    for name, pin in PINS.items():
        tree = compiler.WORK / name
        meta = compiler.revision(tree)
        if meta["commit"] != pin:
            raise ValueError("wrong version")
        for tool in ("cairo-compile", "sierra-compile"):
            meta[tool] = compiler.digest(tree / "target/release" / tool)
        out[name] = meta
    return out


def files():
    return {file: compiler.digest(HERE / file) for file in FILES}


def build():
    record = {
        "machine": compiler.host(),
        "revisions": revisions(),
        "sources": sources(),
        "files": files(),
        "runs": {},
    }
    CACHE.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        tmp = Path(tmp)
        tool = tmp / "assemble"
        # The standalone backend and the pinned common serialization
        # sidecar have to print identical CASM in each lane.
        record["dependencies"] = compiler.link(compiler.WORK / "balanceplan", tool)
        for tree in PINS:
            print(tree, flush=True)
            record["runs"][tree] = {
                name: compiler.compile_one(
                    compiler.WORK / tree, tool, tmp, name, source
                )
                for name, source in record["sources"].items()
            }
    if files() != record["files"] or revisions() != record["revisions"]:
        raise ValueError("changed during capture")
    return record


def load(path=CAPTURE):
    data = json.loads(gzip.decompress(path.read_bytes()))
    if data["files"] != files() or data["sources"] != sources():
        raise ValueError("stale sources")
    if {tree: rev["commit"] for tree, rev in data["revisions"].items()} != PINS:
        raise ValueError("wrong compiler")
    if set(data["runs"]) != PINS.keys() or any(
        rows.keys() != data["sources"].keys() for rows in data["runs"].values()
    ):
        raise ValueError("missing functions")
    return data


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    if dest.exists():
        raise ValueError("use a fresh path")
    blob = gzip.compress(
        json.dumps(build(), sort_keys=True, separators=(",", ":")).encode(), mtime=0
    )
    with dest.open("xb") as out:
        out.write(blob)
    print("bytes", len(blob))
