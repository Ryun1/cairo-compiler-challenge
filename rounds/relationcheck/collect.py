"""Produce relocatable signed arithmetic comparisons without editing either tree."""

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

from examples_linear import HERE, sources

# isort: split
from entries import capture

TEMP = capture.WORK / "relationcheckrun"
PRIOR = ("signedreturn", "0c9651fc5b59338e9d7e27d596af300d53fe5080")
BASE = ("relation", "3bbc7bd241b0b0c60021b5b4139ba4558a79503f")


def pins():
    files = (
        HERE / "examples_linear.py",
        HERE / "collect.py",
        HERE.parent / "signedparamscheck/assemble.rs",
        HERE.parent / "translation/capture.py",
    )
    return {str(f.relative_to(HERE.parent)): capture.digest(f) for f in files}


def sample(arm, group):
    return [arm, hashlib.sha256(json.dumps(group, sort_keys=True).encode()).hexdigest()]


def compile_one(tree, driver, root, name, body):
    def run(*args):
        return subprocess.check_output(
            args, text=True, cwd=tree, env=capture.ENV, timeout=90
        )

    f = root / f"{name}.cairo"
    f.write_text(body)
    si, ca = root / "p.sierra", root / "p.casm"
    run(tree / "target/release/cairo-compile", "-s", f, si)
    run(tree / "target/release/sierra-compile", si, ca)
    entries, words, hints, casm = run(driver, si).split("\n", 3)
    if ca.read_text() != casm:
        raise ValueError("assembly mismatch")
    return {
        "sierra": si.read_text(),
        "words": json.loads(words),
        "hints": hints,
        "casm": casm,
        "entries": json.loads(entries),
    }


def build(left=PRIOR, right=BASE, inputs=None):
    inputs = sources() if inputs is None else inputs
    trees = {"A": capture.WORK / left[0], "B": capture.WORK / right[0]}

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
            "inputs": inputs,
            "revisions": revisions(),
            "deps": deps,
            "scripts": pins(),
        }
        for arm in "ABBA":
            t = trees[arm]
            if d["revisions"][arm]["commit"] != (left if arm == "A" else right)[1]:
                raise ValueError("unrecognized checkout")
            result = {
                n: compile_one(t, root / arm, root, n, body)
                for n, body in inputs.items()
            }
            if d["programs"].setdefault(arm, result) != result:
                raise ValueError("unstable compiler")
            row = sample(arm, result)
            d["samples"].append(row)
            print(*row, flush=True)
        if revisions() != d["revisions"]:
            raise ValueError("compiler drift")
    return d


def verify(d, left=PRIOR, right=BASE, inputs=None):
    inputs = sources() if inputs is None else inputs
    if (
        d["inputs"] != inputs
        or set(d["programs"]) != {"A", "B"}
        or pins() != d["scripts"]
    ):
        raise ValueError("wrong inputs")
    for arm in "AB":
        if (
            d["revisions"][arm]["commit"] != (left if arm == "A" else right)[1]
            or d["programs"][arm].keys() != inputs.keys()
        ):
            raise ValueError("wrong revision or coverage")
    if d["samples"] != [sample(a, d["programs"][a]) for a in "ABBA"]:
        raise ValueError("receipt drift")


if __name__ == "__main__":
    data = build()
    verify(data)
    with (HERE / "images.json").open("x") as fp:
        json.dump(data, fp, sort_keys=True, indent=0, separators=(",", ":"))
        fp.write("\n")
