"""Reject changed guard directions and wrong reachable payloads in accepted candidate methods."""

from collections import Counter
from itertools import product

from measure_meet import SUITE, image
from methods_meet import METHODS, bind, expected, joins, replay


def attack(ty, name, raw, f):
    def edited(pc, w):
        words = raw["words"].copy()
        words[pc] = w
        return replay.bind(ty, dict(raw, words=words))[name]

    # Exchange two equally typed first comparison inputs. Both programs
    # remain well-formed, so only the semantic comparison should fail.
    op = next(pc for pc in f.code if f.pc <= pc < f.end and f.code[pc].flags == 18473)
    i = f.code[op]
    reverse = edited(op, raw["words"][op] + (i.rhs - i.dst) + ((i.dst - i.rhs) << 32))
    changed = False
    faults = {}
    for row in product(range(3), repeat=3):
        want = replay.encode(expected(name, ty, row))
        joins.require(replay.run(f, row)[0] == want, "original disagreement")
        changed |= replay.run(reverse, row)[0] != want
        if want[0] is not None:
            faults[want[0]] = row
    joins.require(changed, f"accepted reversed comparison {name}_{ty}")

    # Redirect each observed panic tag to a *different* valid payload.
    # Recheck the same input. The panic must still occur, but with the
    # incorrect tag. This avoids counting malformed images as detections.
    for payload, row in faults.items():
        (pc,) = [p for p, i in f.code.items() if i.flags == 18438 and i.imm == payload]
        swap = edited(pc + 1, payload + 1)
        got = replay.run(swap, row)[0]
        joins.require(got == (payload + 1, (), ()), f"payload mutation {name}_{ty}")
    return len(faults)


def check(d):
    counts = Counter()
    with bind():
        for key in d["inputs"]:
            ty = key.split("_")[1]
            raw = image(d, "B", key)
            funcs = replay.bind(ty, raw)
            joins.require(funcs.keys() == METHODS.keys(), "missing methods")
            for name, f in funcs.items():
                counts["payloads"] += attack(ty, name, raw, f)
                counts["directions"] += 1
    print(dict(counts))


if __name__ == "__main__":
    check(SUITE.read())
