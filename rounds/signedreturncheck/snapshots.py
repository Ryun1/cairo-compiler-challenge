"""Immutable signed return images, with independently derived function offsets."""

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from cases import sources

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "translation"))
import capture

TEMP = capture.WORK / "signedreturncheckrun"
SNAP = HERE / "images.json"
TREES = {"A": "contextual", "B": "signedreturn"}
PINS = {
    "A": "24b7d3c6cef2881507b0c02efb104be3ad9a4c8a",
    "B": "0c9651fc5b59338e9d7e27d596af300d53fe5080",
}


def pins():
    files = (
        HERE / "cases.py",
        HERE / "snapshots.py",
        HERE.parent / "signedparamscheck/assemble.rs",
        HERE.parent / "translation/capture.py",
    )
    return {str(f.relative_to(HERE.parent)): capture.digest(f) for f in files}


def sample(arm, group):
    return [arm, hashlib.sha256(json.dumps(group, sort_keys=True).encode()).hexdigest()]


def build():
    trees = {a: capture.WORK / t for a, t in TREES.items()}

    def revisions():
        return {
            a: dict(
                **capture.revision(t),
                frontend=capture.digest(t / "target/release/cairo-compile"),
                backend=capture.digest(t / "target/release/sierra-compile"),
            )
            for a, t in trees.items()
        }

    TEMP.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        root = Path(tmp)
        old = capture.HERE
        try:
            capture.HERE = HERE.parent / "signedparamscheck"
            deps = {k: capture.link(v, root / k) for k, v in trees.items()}
        finally:
            capture.HERE = old
        d = {
            "machine": capture.host(),
            "programs": {},
            "samples": [],
            "inputs": sources(),
            "revisions": revisions(),
            "deps": deps,
            "scripts": pins(),
        }
        for arm in "ABBA":
            t = trees[arm]
            if d["revisions"][arm]["commit"] != PINS[arm]:
                raise ValueError("unrecognized checkout")
            result = {}

            def run(*args, cwd=t):
                return subprocess.check_output(
                    args, text=True, cwd=cwd, env=capture.ENV, timeout=90
                )

            for name, s in d["inputs"].items():
                f = root / f"{name}.cairo"
                f.write_text(s)
                si, ca = root / "p.sierra", root / "p.casm"
                run(t / "target/release/cairo-compile", "-s", f, si)
                run(t / "target/release/sierra-compile", si, ca)
                entries, words, hints, casm = run(root / arm, si).split("\n", 3)
                if ca.read_text() != casm:
                    raise ValueError("assembly mismatch")
                result[name] = {
                    "sierra": si.read_text(),
                    "words": json.loads(words),
                    "hints": hints,
                    "casm": casm,
                    "entries": json.loads(entries),
                }
            if d["programs"].setdefault(arm, result) != result:
                raise ValueError("unstable compiler")
            row = sample(arm, result)
            d["samples"].append(row)
            print(*row, flush=True)
        if revisions() != d["revisions"]:
            raise ValueError("compiler drift")
    return d


def verify(d):
    if (
        d["inputs"] != sources()
        or set(d["programs"]) != set(TREES)
        or pins() != d["scripts"]
    ):
        raise ValueError("wrong inputs")
    for arm in TREES:
        if (
            d["revisions"][arm]["commit"] != PINS[arm]
            or d["programs"][arm].keys() != sources().keys()
        ):
            raise ValueError("wrong revision or coverage")
    if d["samples"] != [sample(a, d["programs"][a]) for a in "ABBA"]:
        raise ValueError("receipt drift")


if __name__ == "__main__":
    d = build()
    verify(d)
    with SNAP.open("x") as fp:
        json.dump(d, fp, sort_keys=True, indent=0, separators=(",", ":"))
        fp.write("\n")
