"""Assembled signed region validation with per-position failure probes."""

import argparse
import json
from collections import Counter, defaultdict

from deltas import compare
from images_drift import Bill, require
from invoices import IMAGE, NEW, OLD, build, collect, sources
from prove_drift import prove


def check(d):
    collect.verify(d, OLD, NEW, sources())
    groups = {"changed": Counter(), "controls": Counter()}
    rows = defaultdict(list)
    for k in sorted(d["inputs"]):
        old, new = (d["programs"][arm][k] for arm in "AB")
        a, b = Bill(k, old, False), Bill(k, new, True)
        require((old != new) == b.changed, "control drift")
        stats, examples = compare(a, b)
        print(
            k,
            (len(a.words), len(b.words)),
            examples[None],
            examples[0],
            examples.get(a.count - 1),
            flush=True,
        )
        groups["changed" if b.changed else "controls"].update(stats)
        kind = "controls" if not a.spine else "long" if a.n > 8 else a.kind
        rows[(a.w, kind)].append((k, a, b))
    for tag, numbers in groups.items():
        print(tag, dict(sorted(numbers.items())), flush=True)
    total = paths = 0
    for (width, group), cases in sorted(rows.items()):
        tm, p = prove(cases)
        print(width, group, tm, p, flush=True)
        total += tm
        paths += p
    print("templates", total, "paths", paths)
    require(total == 80 and paths == 652, "proof coverage")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    data = json.loads(IMAGE.read_text())
    check(data)
    if args.rebuild:
        fresh = build()
        for k in ("inputs", "programs", "revisions", "samples", "deps", "scripts"):
            require(data[k] == fresh[k], "rebuild drift " + k)
