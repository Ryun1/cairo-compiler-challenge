"""Replay the typed arithmetic and source failure windows, optionally rebuilding all receipts."""

import argparse
import gzip
import json
from collections import Counter

from margins import prove_inputs
from sections import Program, require
from settle import compare
from updates import IMAGE, NEW, OLD, build, collect, sources, suite


def verify(d):
    collect.verify(d, OLD, NEW, sources())
    totals = {"changed": Counter(), "controls": Counter()}
    for key, u in suite().items():
        try:
            left, right = (d["programs"][arm][key] for arm in "AB")
            a, b = Program(u, left, False), Program(u, right, True)
            require((left != right) == b.changed, "control changed")
            stats, samples = compare(a, b)
        except Exception as err:
            raise ValueError("failed " + key) from err
        totals["changed" if b.changed else "controls"].update(stats)
        print(
            key,
            (len(a.words), len(b.words)),
            samples[None],
            samples[1],
            samples.get(len(u.terms)),
            flush=True,
        )
    for key, c in totals.items():
        print(key, dict(sorted(c.items())), flush=True)
    observed = totals["changed"] + totals["controls"]
    require(
        observed["programs"] == 132
        and observed["mutations"] == 84
        and observed["wrong_bits"] == 14888
        and observed["hidden_faults"] == 344,
        "missing controls or hint challenges",
    )
    require(
        not any(
            observed[k]
            for k in (
                "slower_return",
                "slower_fault",
                "more_rc_return",
                "more_rc_fault",
            )
        ),
        "instruction or range-check regression",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    d = json.loads(gzip.decompress(IMAGE.read_bytes()))
    verify(d)
    prove_inputs()
    if args.rebuild:
        fresh = build()
        for key in d.keys() - {"machine"}:
            require(fresh[key] == d[key], "rebuild drift " + key)
