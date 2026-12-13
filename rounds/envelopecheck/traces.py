"""Replay every path of every distinct machine image in the Lean kernel."""

import argparse
import gzip
import json

from sections import Program, require
from symbols import prove, states
from updates import IMAGE, NEW, OLD, collect, sources, suite


def groups(d, long):
    batch = []
    size = 0
    for key, u in suite().items():
        for arm in "AB":
            f = Program(u, d["programs"][arm][key], arm == "B")
            if arm == "B" and not f.changed:
                require(
                    d["programs"]["A"][key] == d["programs"][arm][key],
                    "changed control",
                )
                continue
            count = len(list(states(f)))
            if (len(f.tests) > 8) != long:
                continue
            label = key + "_" + arm
            if long:
                for j in range(0, count, 5):
                    yield [(label, f)], range(j, min(j + 5, count))
            else:
                if size + count > 88:
                    yield batch, None
                    batch = []
                    size = 0
                batch.append((label, f))
                size += count
    if batch:
        yield batch, None


def check(d, long):
    collect.verify(d, OLD, NEW, sources())
    count = 0
    for rows, selection in groups(d, long):
        n = prove(rows, selection)
        count += n
        print(rows[0][0], selection, n, count, flush=True)
    require(count == (260 if long else 1388), "wrong path coverage")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--long", action="store_true")
    args = parser.parse_args()
    check(json.loads(gzip.decompress(IMAGE.read_bytes())), args.long)
