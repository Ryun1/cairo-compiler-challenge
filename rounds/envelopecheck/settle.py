"""Evaluate every prefix in mathematical integers separately from the emitted checks."""

import copy
import itertools
import random
import sys
from collections import Counter

from sections import BRIDGES, W, branch_code, require
from updates import HERE

sys.path.insert(1, str(HERE.parent / "driftcheck"))
from deltas import VM

# isort: split
from evaluate import Invalid, P, alternatives
from plan import label


def inputs(u):
    r, h = u.r, u.h
    values = (-r, 1 - r, -1, 0, 1, r - 2, r - 1)
    direction = -1 if u.sub else 1
    for args in itertools.product(values, repeat=len(u.slots)):
        totals = itertools.accumulate(u.values((0, *args)), initial=0)
        starts = {-h, 1 - h, -1, 0, 1, h - 2, h - 1}
        for total in totals:
            value = direction * total
            for bound in (-h - 1, -h, 0, h - 1, h):
                if -h <= bound - value < h:
                    starts.add(bound - value)
        for b in sorted(starts):
            yield (b, *args)
    rng = random.Random(0x5F22 + u.w + len(u.terms))
    for _ in range(48):
        yield (rng.randrange(-h, h), *(rng.randrange(-r, r) for _ in u.slots))


def oracle(u, row):
    x = row[0]
    require(
        -u.h <= x < u.h and all(-u.r <= v < u.r for v in row[1:]), "ill typed input"
    )
    first = None
    for j, v in enumerate(u.values(row), start=1):
        x = x - v if u.sub else x + v
        if x >= u.h or x < -u.h:
            return label(u.w, u.op, x >= u.h), (), j
        if j == 1:
            first = x
            if u.kind == "pause" and x == 0:
                return "freeze", (), "freeze"
    return None, (first, x) if u.kind == "live" else (x,), None


def expected(f, row):
    u = f.u
    h = u.h
    bits = []
    checks = []

    def ret(msg, *values):
        panic = None if msg is None else int.from_bytes(msg.encode(), "big")
        return (panic, tuple(v % P for v in values), tuple(checks)), bits

    vals = u.values(row)
    p = row[0]
    first = None
    start = 0
    for end in f.regions:
        t = sum(vals[start:end])
        require(-h <= t < h, "subtotal outside source type")
        start = end
        p = p - t if u.sub else p + t
        if end not in f.tests:
            require(u.kind == "fixed" and end == 3 and t == 1, "wrong trim")
            if p == (-h - 1 if u.sub else h):
                return ret(label(u.w, u.op, not u.sub))
            continue
        ok = -h <= p < h
        bits.append(ok)
        if not ok:
            high = p >= h
            bits.append(high)
            checks.append(p - h if high else W + h + p)
            return ret(label(u.w, u.op, high))
        checks.append(p + h)
        if u.w < 128:
            checks.append(p + W - h)
        if end == 1:
            first = p
            if u.kind == "pause" and p == 0:
                return ret("freeze")
    return ret(None, first, p) if f.pair else ret(None, p)


def mutate(f):
    u = f.u
    if f.scale:
        pc = f.scale[0]
    elif u.kind in BRIDGES:
        pc = next(i for i, inst in f.code.items() if inst.flags in (18468, 18470))
    else:
        require(u.kind == "fixed" and f.code[0].imm == 20, "unexpected literal")
        pc = 0
    words = f.words.copy()
    words[pc + 1] += 1
    bad = copy.copy(f)
    bad.code = branch_code(words)
    row = (7, *[j + 1 for j, _ in enumerate(u.slots)])
    require(
        VM(bad, row).run()[:2] != expected(f, row)[0][:2], "corrupt update survived"
    )


def compare(a, b):
    u = b.u
    forced = set()
    paths = set()
    examples = {}
    seen = set()
    stats = Counter(programs=1, words_A=len(a.words), words_B=len(b.words))
    for row in inputs(u):
        fault, values, stop = oracle(u, row)
        source = (
            int.from_bytes(fault.encode(), "big") if fault is not None else None,
            tuple(v % P for v in values),
        )
        costs = []
        for arm, f in zip("AB", (a, b), strict=True):
            want, flags = expected(f, row)
            vm = VM(f, row)
            require(want[:2] == source, "guard model changed first outcome")
            actual = vm.run()
            if want != actual or flags != vm.bits:
                raise ValueError((row, arm, want, actual, flags, vm.bits))
            costs.extend([vm.steps, len(vm.checks)])
            if arm == "B":
                seen.update(vm.visited)
            witness = (arm, tuple(flags), stop == "freeze")
            if witness not in forced:
                forced.add(witness)
                require(
                    VM(f, row, P - 1).run() == want, "nonbinary witness altered outcome"
                )
                stats["nonbinary"] += 1
                for bad in alternatives(flags):
                    try:
                        VM(f, row, P - 1, bad).run()
                    except Invalid as err:
                        require(str(err) == "failed RC", "wrong rejection mode")
                        stats["wrong_bits"] += 1
                    else:
                        raise ValueError("incorrect witness admitted")
        examples.setdefault(stop, costs)
        tag = "return" if stop is None else "fault"
        stats[tag] += 1
        if costs[0] < costs[2]:
            stats["slower_" + tag] += 1
        if costs[1] < costs[3]:
            stats["more_rc_" + tag] += 1
        paths.add(stop)
        final = row[0] + (-1 if u.sub else 1) * sum(u.values(row))
        if type(stop) is int and -u.h <= final < u.h:
            stats["hidden_faults"] += 1
    require(None in paths and len(paths) > 1, "missing pass/fail")
    if u.kind == "pause":
        require("freeze" in paths, "missing early pause")
    if b.changed:
        require(set(range(1, len(u.terms) + 1)) <= paths, "uncovered first fault")
        require(not stats["hidden_faults"], "unjustified fusion")
        mutate(b)
        stats["mutations"] += 1
    else:
        require(stats["hidden_faults"] > 0, "missing masked error control")
    stats.update(instructions=len(b.code), visited=len(seen))
    return stats, examples
