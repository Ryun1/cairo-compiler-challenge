"""Capture module entries and standalone caller assembly on exactly the same source."""

import gzip
import json
import subprocess
import tempfile
from pathlib import Path

from probes import HERE, helpers, require, sources

# isort: split
from compile_invoices import contracts, scan, verify
from corpus import hash_of
from scenarios import IMAGE, program_set

OLD = scan.TARGET
NEW = ("lateinline", "4f3c798bef2334b0ac4aa55304fb4784889fb63e")
OUTPUT = HERE / "images.json.gz"
TEMP = scan.capture.WORK / "latecheckrun"


def inputs():
    return program_set() | helpers.targets() | sources()


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def binding(tree, modules):
    # Friendly-name output binds the shared module roots. The numerical
    # entry table itself comes from the real assembler in collect.build.
    names = {}
    TEMP.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        path = Path(tmp)
        for key, text in modules.items():
            source = path / (key + ".cairo")
            source.write_text(text)
            dst = path / "named.sierra"
            subprocess.run(
                [tree / "target/release/cairo-compile", "-sr", source, dst],
                check=True,
                cwd=tree,
                env=scan.capture.ENV,
                timeout=90,
            )
            names[key] = dst.read_text()
    return names


def validate(d):
    scan.collect.verify(d, OLD, NEW, inputs())
    ledger, singles = read(IMAGE), read(helpers.OUTPUT)
    verify(ledger)
    helpers.confirm(singles)
    require(d["names_digest"] == hash_of(d["names"]), "name drift")
    for key, old in singles["images"].items():
        require(d["programs"]["A"][key] == old, "isolated ledger drift " + key)
    for arm in "AB":
        require(d["names"][arm].keys() == program_set().keys(), "unbound modules")
        for key, old in ledger["images"].items():
            p = dict(d["programs"][arm][key], named=d["names"][arm][key])
            contracts(key, p)
            if arm == "A":
                require(p == old, "shared ledger drift " + key)


def build():
    d = scan.collect.build(OLD, NEW, inputs())
    names = {}
    for arm, (path, _) in zip("AB", (OLD, NEW), strict=True):
        tree = scan.capture.WORK / path
        names[arm] = binding(tree, program_set())
        require(
            scan.capture.revision(tree)["commit"] == d["revisions"][arm]["commit"],
            "compiler drift",
        )
        require(
            scan.capture.digest(tree / "target/release/cairo-compile")
            == d["revisions"][arm]["frontend"],
            "frontend drift",
        )
    d["names"] = names
    d["names_digest"] = hash_of(names)
    validate(d)
    return d


if __name__ == "__main__":
    data = build()
    with OUTPUT.open("xb") as f:
        f.write(
            gzip.compress(
                json.dumps(data, sort_keys=True, separators=(",", ":")).encode(),
                mtime=0,
            )
        )
