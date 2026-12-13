"""Capture each release pair against its own unmodified serializer and both actual CLIs."""

import argparse
import gzip
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from cases_order import sources

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "assemblycheck"))
from corpus import require

# isort: split
import collect

capture = collect.capture
SCRATCH = capture.WORK / "ordercheckrun"
PAIRS = ("integrated", "standalone")


def pair(name):
    if name == "integrated":
        return (
            ("certified", "af2058f56c179ff71c60c061ea736c0134499f9f"),
            ("order", "23162d5c28fc42e5c0f75bf4002d70b90230cbdf"),
        )
    require(name == "standalone", "unknown pair")
    from port_order import PORT

    return (("base", "5972a12ede7ef3e197da187f10c5ff20ca47278b"), ("uporder", PORT))


def verify(name, data):
    left, right = pair(name)
    collect.verify(data, left, right, sources())
    require(data["script"] == capture.digest(Path(__file__)), "capture script drift")
    require(data["serializer"] == left[1], "wrong assembler")
    require(
        set(data["deps"])
        == {
            "cairo_lang_sierra",
            "cairo_lang_sierra_type_size",
            "cairo_lang_sierra_to_casm",
        },
        "missing rlibs",
    )


def output(name):
    return HERE / (name + ".json.gz")


def read(name):
    d = json.loads(gzip.decompress(output(name).read_bytes()))
    verify(name, d)
    return d


def build(name):
    left, right = pair(name)
    trees = {"A": capture.WORK / left[0], "B": capture.WORK / right[0]}

    def revisions():
        return {
            arm: dict(
                **capture.revision(t),
                frontend=capture.digest(t / "target/release/cairo-compile"),
                backend=capture.digest(t / "target/release/sierra-compile"),
            )
            for arm, t in trees.items()
        }

    data = {
        "machine": capture.host(),
        "inputs": sources(),
        "scripts": collect.pins(),
        "script": capture.digest(Path(__file__)),
        "serializer": left[1],
        "programs": {},
        "samples": [],
        "revisions": revisions(),
    }
    for arm, pin in zip("AB", (left, right), strict=True):
        require(data["revisions"][arm]["commit"] == pin[1], "revision drift")
    subprocess.run(
        [
            "git",
            "diff",
            "--exit-code",
            left[1],
            right[1],
            "--",
            ".",
            ":(exclude)crates/cairo-lang-lowering/",
        ],
        cwd=trees["B"],
        check=True,
    )
    SCRATCH.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=SCRATCH) as tmp:
        root = Path(tmp)
        driver = root / "assemble"
        old = capture.HERE
        try:
            capture.HERE = HERE.parent / "signedparamscheck"
            data["deps"] = capture.link(trees["A"], driver)
        finally:
            capture.HERE = old
        print("assembler linked", name, flush=True)
        for arm in "ABBA":
            tree = trees[arm]
            group = {}
            for k, text in data["inputs"].items():
                raw = collect.compile_one(tree, driver, root, k, text)
                dst = root / "friendly.sierra"
                subprocess.run(
                    [
                        tree / "target/release/cairo-compile",
                        "-sr",
                        root / (k + ".cairo"),
                        dst,
                    ],
                    cwd=tree,
                    env=capture.ENV,
                    timeout=90,
                    check=True,
                )
                group[k] = dict(raw, named=dst.read_text())
            require(
                data["programs"].setdefault(arm, group) == group, "unstable compiler"
            )
            sample = collect.sample(arm, group)
            print(*sample, flush=True)
            data["samples"].append(sample)
    require(revisions() == data["revisions"], "tool drift")
    verify(name, data)
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("pair", choices=PAIRS)
    args = p.parse_args()
    data = build(args.pair)
    if output(args.pair).exists():
        old = read(args.pair)
        for k in data.keys() - {"machine"}:
            require(old[k] == data[k], "capture drift " + k)
    else:
        with output(args.pair).open("xb") as fp:
            fp.write(
                gzip.compress(
                    json.dumps(data, sort_keys=True, separators=(",", ":")).encode(),
                    mtime=0,
                )
            )
