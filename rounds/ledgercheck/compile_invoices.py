"""Collect the whole-program image and identify each named transaction root."""

import gzip
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from scenarios import HERE, IMAGE, MODES, WIDTHS, cases, program_set

sys.path.insert(1, str(HERE.parent / "assemblycheck"))
import scan

# isort: split
from corpus import hash_of, require
from plan import BOOL
from routing import declarations, result

TEMP = scan.capture.WORK / "ledgercheckrun"
ORDER = (*MODES, *reversed(MODES))


def contracts(name, image):
    w = int(name.split("_")[1])
    args = ["RangeCheck", f"i{w}", *([f"i{w // 2}"] * 4), *([f"u{w // 2}"] * 4), BOOL]
    out = "RangeCheck, " + result(w, 4)
    entries = image["entries"]
    funcs = list(declarations(image["sierra"], entries))
    labels = re.findall(r"^([^\n]+)@F([0-9]+)\(", image["named"], re.MULTILINE)
    require(len(entries) == len(labels) >= len(cases()), "incomplete function list")
    for j, (sym, index) in enumerate(labels):
        require(j == int(index), "friendly label offset")
        if j < len(cases()):
            require(sym == f"{name}::{name}::{cases()[j].name}", "method order")
            require(funcs[j][:2] == (args, out), "typed public entry")
    return funcs


def verify(d):
    sources = program_set()
    require(
        d["build"]["commit"] == scan.TARGET[1] and sources == d["sources"],
        "entry source drift",
    )
    require(d["images"].keys() == sources.keys(), "program coverage")
    for name, img in d["images"].items():
        contracts(name, img)
    receipts = [
        [key, hash_of(d["images"][key])]
        for mode in ORDER
        for w in WIDTHS
        for key in [f"ledger_{w}_{mode}"]
    ]
    require(d["receipts"] == receipts, "unstable capture")


def build():
    tree = scan.capture.WORK / scan.TARGET[0]
    TEMP.mkdir(exist_ok=True)
    d = {
        "machine": scan.capture.host(),
        "build": scan.snapshot(tree),
        "images": {},
        "sources": program_set(),
        "receipts": [],
    }
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        path = Path(tmp)
        driver = path / "driver"
        d["libraries"] = scan.assembler(tree, driver)
        for mode in ORDER:
            for w in WIDTHS:
                name = f"ledger_{w}_{mode}"
                img = scan.collect.compile_one(
                    tree, driver, path, name, d["sources"][name]
                )
                named = path / "named.sierra"
                subprocess.run(
                    [
                        tree / "target/release/cairo-compile",
                        "-sr",
                        path / (name + ".cairo"),
                        named,
                    ],
                    cwd=tree,
                    env=scan.capture.ENV,
                    timeout=90,
                    check=True,
                )
                img["named"] = named.read_text()
                contracts(name, img)
                require(
                    d["images"].setdefault(name, img) == img, "different second image"
                )
                d["receipts"].append([name, hash_of(img)])
                print(name, len(img["words"]), len(img["entries"]), flush=True)
            require(scan.snapshot(tree) == d["build"], "checkout drift")
    verify(d)
    return d


if __name__ == "__main__":
    d = build()
    with IMAGE.open("xb") as out:
        out.write(
            gzip.compress(
                json.dumps(d, sort_keys=True, separators=(",", ":")).encode(), mtime=0
            )
        )
