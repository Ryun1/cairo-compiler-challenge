"""Recheck the pinned recordings, source generator, arithmetic and CASM translations."""
import json
import subprocess
import tempfile
from pathlib import Path

import run
import translate
import core
import signature
import product
import contract
import classes

BASE = "0068638b66b764fbbace91b2090c4d75f74df4ce"
PRODUCT = "de542b264538ae2996a6a6c55018236f67d5374c"
FIRST = "b8927d6d0a690990b2603bf36985d92e7f6e9253"


def load(name):
    return json.loads((run.HERE/(name+".json")).read_text())


def check_series(first, expected, repeat=None):
    data = load(first)
    if repeat and data != load(repeat):
        raise ValueError(f"Unstable repeat {first}")
    if [data["revisions"][arm]["commit"] for arm in "AB"] != [BASE, expected]:
        raise ValueError("Wrong compiler pair")
    return data


def compose():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)/"Composed.lean"
        path.write_text("\n".join((run.HERE/(name+".lean")).read_text()
                                  for name in ("Arithmetic","Product","Composition")))
        out = subprocess.check_output(["lean","-DwarningAsError=true",path],text=True)
        if "sorryAx" in out or "'Checked.Region.certified'" not in out:
            raise ValueError("Unproved composition theorem")
        print(out)


def main():
    compose()
    control = check_series("control",BASE)
    if run.verify(control):
        raise ValueError("Same-code differences")
    run.review(control)
    measured = check_series("one",FIRST,"two")
    run.review(measured)
    if control["samples"][0] != measured["samples"][0]:
        raise ValueError("Control drift")
    signature.review(check_series("sig",FIRST,"sig-repeat"))
    changes = core.review(check_series("core",FIRST))
    print("corelib changes",len({row[0] for row in changes}))
    for row in changes:
        if row[2] < row[3]:
            print("increase",*row)
    checked = load("checked")
    if checked["compiler"]["commit"] != FIRST:
        raise ValueError("Wrong translation compiler")
    translate.review(checked)
    print(checked["proof"])
    updated = check_series("product-one",PRODUCT,"product-two")
    run.review(updated)
    if measured["samples"][0] != updated["samples"][0]:
        raise ValueError("Baseline drift")
    signature.review(check_series("product-sig",PRODUCT,"product-sig-repeat"))
    product.review(check_series("pack-a",PRODUCT,"pack-b"))
    emitted = load("product-checked")
    if emitted["compiler"]["commit"] != PRODUCT:
        raise ValueError("Unexpected compiler")
    translate.review(emitted)
    contracts = check_series("classes",PRODUCT)
    if contracts["runner"] != run.digest(Path(contract.__file__)):
        raise ValueError("Changed class driver")
    classes.review(contracts)
    latest = check_series("product-core",PRODUCT)
    if latest["baseline"] != load("core")["baseline"]:
        raise ValueError("Corelib baseline drift")
    changes = core.review(latest)
    print("product corelib changes",len({r[0] for r in changes}))
    for row in changes:
        if row[2] < row[3]:
            print("increase",*row)


if __name__ == "__main__":
    main()
