"""Cross-check two-term synthesis in the real assembly of standalone callers."""

import argparse
import json
from collections import Counter

from decode_pairs import Pair
from prove_pairs import prove
from replay_pairs import compare
from source_pairs import IMAGE, NEW, OLD, build, collect, sources

# isort: split
from routing import require


def verify(d):
    collect.verify(d, OLD, NEW, sources())
    groups = {"changed": Counter(), "controls": Counter()}
    traces = {}
    for key in sorted(d["inputs"]):
        left, right = (d["programs"][arm][key] for arm in "AB")
        a, b = Pair(key, left, False), Pair(key, right, True)
        require((left != right) == b.changed, "control drift")
        counts, sample = compare(a, b)
        print(key, (len(a.words), len(b.words)), sample, flush=True)
        groups["changed" if b.changed else "controls"].update(counts)
        traces.setdefault(a.w, []).append((key, a, b))
    for name, group in groups.items():
        print(name, dict(sorted(group.items())), flush=True)
    for width, rows in sorted(traces.items()):
        paths = prove(rows)
        require(paths == 199, "path coverage")
        print(width, "symbolic paths", paths, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    data = json.loads(IMAGE.read_text())
    verify(data)
    if args.rebuild:
        fresh = build()
        for k in ("inputs", "programs", "revisions", "samples", "deps", "scripts"):
            require(fresh[k] == data[k], "rebuild drift " + k)
