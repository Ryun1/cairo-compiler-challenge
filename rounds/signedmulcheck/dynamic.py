"""Typed signed product and downcast replay on raw assembly words."""

import itertools
import random
import sys
from collections import Counter
from pathlib import Path

from cases import expected

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "signedjoincheck"))
from replay import (
    VM,
    Graph,
    Invalid,
    P,
    W,
    alternatives,
    bounds,
    branch_code,
    hints,
    require,
)

sys.path.remove(str(HERE.parent / "signedjoincheck"))


class Product(Graph):
    def __init__(self, raw, ex, candidate):
        self.raw = raw
        self.ex = ex
        self.candidate = candidate
        self.words = raw["words"]
        self.code = branch_code(self.words)
        self.hints = {} if raw["hints"] == "[]" else hints(raw["hints"])
        self.checks = ex.checks(candidate)
        self.has_rc = bool(self.checks)
        self.branches = [pc for pc, i in self.code.items() if i.flags == 519]
        require(len(self.branches) == ex.flags, "selector count")
        self.check_hints()

    def check_hints(self):
        def ap(n):
            return ("cell", "AP", n)

        def biased(i):
            return ("sum", ("read", ap(i)), ("imm", 1 << (self.ex.width - 1)))

        sites = [pc for pc, i in self.code.items() if i.flags == 2566]
        require(len(sites) == 2 * len(self.checks), "comparison sites")
        want = {}
        for op, i, j in zip(self.checks, sites[::2], sites[1::2], strict=True):
            require(j == i + 2, "nonadjacent comparison")
            want[i] = ("TestLessThan", biased(-1), ("imm", 1 << self.ex.width), ap(0))
            # Signed downcasts bias both tests. Ordinary checked arithmetic
            # only biases the first. Both are observed in mixed programs.
            lhs = biased(-2) if op == "m" else ("read", ap(-2))
            want[j] = ("TestLessThan", lhs, ("imm", W), ap(0))
        if self.has_rc:
            want[len(self.words) - 7] = ("AllocSegment", ap(0))
        require(want == self.hints, "wrong hint operand")


class Panic(Exception):
    pass


def model(g, params, flags):
    ex = g.ex
    h = 1 << (ex.width - 1)
    rc = []
    bits = []
    order = iter(ex.operations)
    checks = iter(g.checks)

    def action(x, op, y):
        require(next(order) == op, "operation order")
        value = {"m": x * y, "a": x + y, "s": x - y}[op]
        ok = -h <= value < h
        if g.candidate and not ex.control and not (ex.retained and op == "a"):
            require(ok, "unsafe elision")
            return value
        require(next(checks) == op, "remaining check order")
        bits.append(ok)
        if ok:
            rc.extend((value + h, value + W - h))
            return value
        high = value >= h
        bits.append(high)
        rc.append(value - h if high else value + W + h)
        label = {"m": "mul", "s": "sub", "a": "add"}[op]
        direction = "Overflow" if op == "m" or high else "Underflow"
        raise Panic(int.from_bytes(f"{ex.out}_{label} {direction}".encode(), "big"))

    try:
        out = expected(ex, params, flags, action)
        require(next(order, None) is next(checks, None) is None, "unexpected operation")
        return (None, tuple(v % P for v in out), tuple(rc)), bits
    except Panic as panic:
        return (panic.args[0], (), tuple(rc)), bits


def values(ex):
    spans = [bounds(ty) for ty in ex.inputs]
    if ex.kind == "basic" and ex.width == 16:
        yield from ((v, True) for v in itertools.product(range(-128, 128), repeat=2))
        return
    grids = [sorted({a, a + 1, b - 1, b, 0, 1, max(-1, a)}) for a, b in spans]
    for xs in itertools.product(*grids):
        yield xs, False
    rng = random.Random(0x5157)
    for _ in range(24):
        yield tuple(rng.randint(a, b) for a, b in spans), False


def replay(g, params, flags, sample, stats):
    inputs = params + flags
    result, bits = model(g, params, flags)
    vm = VM(g, inputs)
    require(vm.run() == result and vm.bits == bits, "ABI, hint or RC")
    require(tuple(vm.decisions) == flags, "predecessor choice")
    if sample and bits:
        require(VM(g, inputs, P - 1).run() == result, "nonbinary flags")
        stats["nonbinary"] += 1
        for forced in alternatives(bits):
            try:
                VM(g, inputs, P - 1, forced).run()
            except Invalid as err:
                require(str(err) == "failed RC", "unrelated rejection")
                stats["bad_hints"] += 1
            else:
                raise ValueError("incorrect branch admitted")
    return result, vm


def differential(a, b):
    stats = Counter()
    visited = set()
    ex = a.ex
    for flags in ex.paths():
        stats["paths"] += 1
        panics = set()
        for i, (values_in, full) in enumerate(values(ex)):
            sample = (i % 127 == 0) if full else (len(values_in) < 4 or i % 5 == 0)
            before, vm_a = replay(a, values_in, flags, sample, stats)
            after, vm_b = replay(b, values_in, flags, sample, stats)
            visited.update(vm_b.visited)
            require(before[:2] == after[:2], "observable changed")
            if after[0] is not None:
                panics.add(after[0])
            stats["ok" if after[0] is None else "panic"] += 1
            stats["pairs"] += 1
            stats["exhaustive"] += full
            stats["negative_cells"] += sum(x > P // 2 for x in after[1])
            stats["rc_before"] += len(before[2])
            stats["rc_after"] += len(after[2])
            stats["steps_before"] += vm_a.steps
            stats["steps_after"] += vm_b.steps
        want = (
            1
            if ex.control or (ex.kind == "dot" and ex.retained)
            else (2 if ex.retained else 0)
        )
        require(len(panics) == want, "missing failure")
    if not ex.control:
        if ex.kind != "dot" or not ex.retained:
            require(visited == set(b.code), "unvisited instruction")
        stats["visited"] += len(visited)
        stats["instructions"] += len(b.code)
    return stats
