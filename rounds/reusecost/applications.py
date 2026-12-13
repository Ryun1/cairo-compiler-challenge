"""Inspect rejected cost gates and compare pre-commit cases against a sealed rerun."""

import hashlib
import re
import sys
from collections import Counter

from snapshot_cost import HERE, NEW, OLD, capture, require

sys.path.insert(1, str(HERE.parent / "lateinline"))
import work

PILOTS = HERE / "pilots.json.gz"
FINAL = HERE / "application.json.gz"


def fingerprint():
    return hashlib.sha256(work.source().encode()).hexdigest()


def inspect(pilots):
    require(pilots["prior"] == OLD[1], "wrong pilot base")
    require(set(pilots["patches"]) == {"pilot", "survivor"}, "missing rejected patch")
    for probe, widths in (
        ("observed", (8, 9)),
        ("observed2", (7, 7)),
        ("observed3", (7, 7)),
    ):
        sizes = re.findall(
            r"^(?:dropped|mixed) (\d+) ", pilots["standalone"][probe], re.MULTILINE
        )
        require(tuple(map(int, sizes)) == widths, "incorrect witness price")
    for name, n in (("loggedA", "17"), ("loggedB", "15")):
        sizes = re.findall(
            r"^reusecost(?:16|128) (\d+) ", pilots["standalone"][name], re.MULTILINE
        )
        require(sizes == [n, n], "incorrect standalone log size")
    original = pilots["pilot"]["samples"][0]["vm"]
    require(pilots["source"] == fingerprint(), "source drift")
    require(len(original) == 1078, "wrong case count")
    require(
        sum(n.startswith("cases::cases::") for n in original) == 991, "missing cases"
    )
    for name in ("pilot", "survivor"):
        data = pilots[name]
        require(data["samples"][0]["vm"] == original, "wrong baseline")
        changes = work.bench.verify(data)
        require(
            all(n.startswith("cases::cases::logged_") for n, *_ in changes),
            "unexpected delta",
        )
        deltas = Counter((k, b - a) for _, k, a, b in changes)
        require(deltas == {("steps", 2): 96, ("gas", 200): 96}, "pilot costs changed")
        print(name, deltas)
    require(pilots["third"]["samples"][0]["vm"] == original, "changed preflight")
    require(not work.bench.verify(pilots["third"]), "preflight drift")


def review():
    pilots = capture.read(PILOTS)
    inspect(pilots)
    data = capture.read(FINAL)
    require(data["source"] == fingerprint() and data["application"], "wrong cases")
    for arm, rev in zip("AB", (OLD, NEW), strict=True):
        require(data["revisions"][arm]["commit"] == rev[1], "wrong revision")
    require(data["samples"] == pilots["third"]["samples"], "pre-commit counters differ")
    require(not work.bench.verify(data), "new counter delta")
    print("991 workload cases and 87 Starknet tests matched on all counters")


if __name__ == "__main__":
    review()
