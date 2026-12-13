"""Use both pinned frontends/backends and bind a shared, unchanged word serializer."""

import gzip
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from accounts import sources

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "assemblycheck"))
from corpus import require

# isort: split
import collect

A = ("envelope", "b1225347895b106c6d332ff5c2106d363cddc665")
B = ("crest", "e1f000cd8b1596549363ee538b703059bd1eb65e")
OUT = HERE / "images.json.gz"
capture = collect.capture
SCRATCH = capture.WORK / "crestcheckrun"


def validate(d):
    collect.verify(d, A, B, sources())
    require(d["script"] == capture.digest(Path(__file__)), "capture code differs")
    require(d["serializer"] == B[1], "wrong serializer")
    require(
        set(d["deps"])
        == {
            "cairo_lang_sierra",
            "cairo_lang_sierra_type_size",
            "cairo_lang_sierra_to_casm",
        },
        "wrong word dependencies",
    )


def build():
    trees = {"A": capture.WORK / A[0], "B": capture.WORK / B[0]}

    def revisions():
        return {
            a: dict(
                **capture.revision(t),
                frontend=capture.digest(t / "target/release/cairo-compile"),
                backend=capture.digest(t / "target/release/sierra-compile"),
            )
            for a, t in trees.items()
        }

    d = {
        "machine": capture.host(),
        "scripts": collect.pins(),
        "inputs": sources(),
        "script": capture.digest(Path(__file__)),
        "serializer": B[1],
        "programs": {},
        "samples": [],
        "revisions": revisions(),
    }
    for arm, pin in zip("AB", (A, B), strict=True):
        require(d["revisions"][arm]["commit"] == pin[1], "wrong revision")
    # There is no old set of rlibs. The sidecar uses only the unchanged
    # assembler. Each call to compile_one also runs that arm's own pinned
    # sierra-compile and compares the complete CASM text, including hints.
    subprocess.run(
        [
            "git",
            "diff",
            "--exit-code",
            A[1],
            B[1],
            "--",
            ".",
            ":(exclude)crates/cairo-lang-lowering/",
        ],
        cwd=trees["B"],
        check=True,
    )
    SCRATCH.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
        t = Path(tmp)
        driver = t / "assemble"
        old = capture.HERE
        try:
            capture.HERE = HERE.parent / "signedparamscheck"
            d["deps"] = capture.link(trees["B"], driver)
        finally:
            capture.HERE = old
        for arm in "ABBA":
            tree = trees[arm]
            group = {}
            for k, body in d["inputs"].items():
                p = collect.compile_one(tree, driver, t, k, body)
                dst = t / "friendly.sierra"
                subprocess.run(
                    [
                        tree / "target/release/cairo-compile",
                        "-sr",
                        t / (k + ".cairo"),
                        dst,
                    ],
                    cwd=tree,
                    env=capture.ENV,
                    timeout=90,
                    check=True,
                )
                group[k] = dict(p, named=dst.read_text())
            require(d["programs"].setdefault(arm, group) == group, "unstable artifacts")
            sample = collect.sample(arm, group)
            print(*sample, flush=True)
            d["samples"].append(sample)
    require(d["revisions"] == revisions(), "compiler drift")
    validate(d)
    return d


def read():
    d = json.loads(gzip.decompress(OUT.read_bytes()))
    validate(d)
    return d


if __name__ == "__main__":
    d = build()
    with OUT.open("xb") as f:
        f.write(
            gzip.compress(
                json.dumps(d, sort_keys=True, separators=(",", ":")).encode(), mtime=0
            )
        )
