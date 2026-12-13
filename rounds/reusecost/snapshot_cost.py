"""Bind materialization probes to both release assemblers and the prior adverse capture."""

import gzip
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "exactcheck"))
import study
from callers import caller
from study import capture, hash_of, require

# isort: split
from scenarios import WIDTHS

OLD = study.NEW
NEW = ("reusecost", "19619d04c4b298e80c08be2f2ed4a0914821d5e2")
OUTPUT = HERE / "images.json.gz"


# The arity matches the exactcheck harness. All four factors are half-width,
# so each product and the difference of the two products is representable.
def extra():
    for w in WIDTHS:
        template = caller("common", w)
        for name, result in {
            "dropped": "let _=x*y-u*v; (x*y,x*y,x*y,x*y)",
            "mixed": "let _=x*y-u*v; (x*y,u*v,x*y,u*v)",
            "single": "let _=x*y-u*v; (x*y,x,y,u)",
            "before": "(x*y-u*v,x*y,x*y,x*y)",
            "after": "(x*y,x*y,x*y,x*y-u*v)",
            "pair": "(x*y-u*v,x*y-u*v,x*y,u*v)",
        }.items():
            body = template.replace("(x*y, u*v, x*y-u*v, x*y-u*v)", result)
            require(body != template, "template drift")
            yield f"{name}_{w}", body


def inputs():
    return study.inputs() | dict(extra())


def validate(d):
    capture.scan.collect.verify(d, OLD, NEW, inputs())
    prior = capture.read(study.OUTPUT)
    study.validate(prior)
    require(d["digest"] == hash_of(d["names"]), "name drift")
    require(d["names"]["A"] == prior["names"]["B"], "wrong baseline roots")
    for k, p in prior["programs"]["B"].items():
        require(p == d["programs"]["A"][k], "baseline assembly differs at " + k)
    for arm in "AB":
        for k in capture.program_set():
            capture.contracts(k, dict(d["programs"][arm][k], named=d["names"][arm][k]))


def build():
    d = capture.scan.collect.build(OLD, NEW, inputs())
    d["names"] = {}
    for arm, pin in zip("AB", (OLD, NEW), strict=True):
        tree = capture.scan.capture.WORK / pin[0]
        d["names"][arm] = capture.binding(tree, capture.program_set())
        require(
            capture.scan.capture.digest(tree / "target/release/cairo-compile")
            == d["revisions"][arm]["frontend"],
            "frontend drift",
        )
    d["digest"] = hash_of(d["names"])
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
