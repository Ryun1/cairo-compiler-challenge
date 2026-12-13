"""Review signed exact arithmetic as a separate delta from the specialization policy."""

import gzip
import json

from callers import HERE, capture, inputs

# isort: split
from corpus import hash_of, require

OLD = capture.OLD
NEW = ("deadmath", "9bf354e35bfa68901568ce537cefba3433f3b337")
OUTPUT = HERE / "images.json.gz"


def validate(d):
    capture.scan.collect.verify(d, OLD, NEW, inputs())
    prior = capture.read(capture.OUTPUT)
    capture.validate(prior)
    require(d["digest"] == hash_of(d["names"]), "unbound names")
    for key in capture.program_set() | capture.helpers.targets():
        require(
            d["programs"]["A"][key] == prior["programs"]["A"][key],
            "wrong archived baseline",
        )
    for arm in "AB":
        for key in capture.program_set():
            p = dict(d["programs"][arm][key], named=d["names"][arm][key])
            capture.contracts(key, p)
    require(prior["names"]["A"] == d["names"]["A"], "baseline entry drift")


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
