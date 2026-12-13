"""Execute the captured words and hints against a signed mathematical oracle."""

import itertools
import random
import sys
from collections import Counter
from pathlib import Path

from examples import bounds, operate

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "chunkcheck"))
from machine import Invalid, Machine, P, Ptr, W, decode, hints, require


class Program:
    def __init__(self, raw, ex, candidate):
        self.words = raw["words"]
        self.code = decode(self.words)
        self.hints = {} if raw["hints"] == "[]" else hints(raw["hints"])
        self.ex = ex
        self.elided = tuple(candidate and ok for ok in ex.erasable())
        self.has_rc = not all(self.elided)
        self.check_hints()

    def check_hints(self):
        def ap(i):
            return ("cell", "AP", i)

        width = 1 << self.ex.width
        sites = [pc for pc, i in self.code.items() if i.flags == 2566]
        require(len(sites) == 2 * self.elided.count(False), "wrong test count")
        expected = {}
        for a, b in zip(sites[::2], sites[1::2], strict=True):
            require(b == a + 2, "unexpected branch")
            expected[a] = (
                "TestLessThan",
                ("sum", ("read", ap(-1)), ("imm", width >> 1)),
                ("imm", width),
                ap(0),
            )
            expected[b] = ("TestLessThan", ("read", ap(-2)), ("imm", W), ap(0))
        if self.has_rc:
            expected[len(self.words) - 7] = ("AllocSegment", ap(0))
        require(self.hints == expected, "hint schema or operand")


class Signed(Machine):
    """A scalar or pair PanicResult with optional RangeCheck implicit."""

    def __init__(self, image, params, truth=1, force=()):
        super().__init__(image, (), 0, 0, truth=truth)
        cells = [Ptr("rc", self.rc)] if image.has_rc else []
        cells.extend(v % P for v in params)
        cells.extend((Ptr("stack", 0), Ptr("halt", 0)))
        self.stack = {20 + i: v for i, v in enumerate(cells)}
        self.fp = self.ap = 20 + len(cells)
        self.force = force
        self.bits = []

    def hint(self, spec):
        super().hint(spec)
        if spec[0] != "AllocSegment":
            dst = self.expression(spec[-1])
            j = len(self.bits)
            self.bits.append(self.read(dst) != 0)
            if j < len(self.force):
                self.stack[dst] = self.truth if self.force[j] else 0

    def step(self):
        require(self.steps < 300, "execution bound")
        i = self.image.code[self.pc]
        if i.flags == 1031:
            require(0 < i.imm < 32, "bad AP advance")
            self.steps += 1
            self.visited.add(self.pc)
            if self.pc in self.image.hints:
                self.hint(self.image.hints[self.pc])
            self.ap += i.imm
            self.pc += i.length
            return True
        return super().step()

    def run(self):
        while self.step():
            pass
        require(
            self.fp == 0 and not self.debits and not self.reads, "unexpected effect"
        )
        if self.image.has_rc:
            require(
                self.read(self.ap - 4) == Ptr("rc", self.rc + len(self.checks)),
                "bad RC return",
            )
        else:
            require(not self.checks, "unexpected RC use")
        tag, x, y = [self.read(self.ap + i) for i in (-3, -2, -1)]
        if tag == 1:
            require(
                (x, y) == (Ptr("panic", 0), Ptr("panic", 1))
                and type(self.panic) is int,
                "wrong panic frame",
            )
            return self.panic, (), tuple(self.checks)
        require(
            tag == 0 and not self.allocated and self.panic is None, "bad success frame"
        )
        require(self.image.ex.pair or x == 0, "bad padding")
        return None, (x, y) if self.image.ex.pair else (y,), tuple(self.checks)


def model(program, params):
    ex = program.ex
    env = {f"x{i}": v for i, v in enumerate(params)}
    for v, ty in zip(params, ex.inputs, strict=True):
        lo, hi = bounds(ty)
        require(lo <= v <= hi, "bad typed input")
    h = 1 << (ex.width - 1)
    rc = []
    bits = []
    for i, (lhs, op, rhs) in enumerate(ex.operations):
        n = operate(env.get(lhs, lhs), op, env.get(rhs, rhs))
        env[f"y{i}"] = n
        ok = -h <= n < h
        if program.elided[i]:
            require(ok, "unsound removal")
            continue
        bits.append(ok)
        if ok:
            rc.append(n + h)
            if 2 * h < W:
                rc.append(n + W - h)
            continue
        high = n >= h
        bits.append(high)
        rc.append(n - h if high else n + W + h)
        label = "add" if op == "+" else "sub"
        kind = "Overflow" if high else "Underflow"
        data = int.from_bytes(f"{ex.out}_{label} {kind}".encode(), "big")
        return (data, (), tuple(rc)), bits
    values = (env["y0"] % P, n % P) if ex.pair else (n % P,)
    return (None, values, tuple(rc)), bits


def inputs(ex):
    spans = [bounds(t) for t in ex.inputs]
    if ex.inputs == ("i8", "i8") and ex.width == 16:
        yield from ((x, True) for x in itertools.product(range(-128, 128), repeat=2))
        return
    if ex.inputs == ("i8",):
        yield from (((x,), True) for x in range(-128, 128))
        return
    grids = [sorted({lo, hi, lo + 1, hi - 1, 0, max(lo, -1), 1}) for lo, hi in spans]
    for values in itertools.product(*grids):
        yield values, False
    rng = random.Random(0xD15EA5E)
    for _ in range(64):
        yield tuple(rng.randint(a, b) for a, b in spans), False


def alternatives(bits):
    # Every witness trace is a prefix of successes followed by zero or one
    # underflow/overflow decision. Force each wrong exit at its first mismatch.
    for i, ok in enumerate(bits):
        prefix = (True,) * i
        if not ok:
            yield prefix + (True,)
            yield prefix + (False, not bits[i + 1])
            break
        yield prefix + (False, True)
        yield prefix + (False, False)


def audit(program, values, sample, stats):
    expected, bits = model(program, values)
    vm = Signed(program, values)
    require(vm.run() == expected and vm.bits == bits, "result, RC or hint mismatch")
    if sample:
        for flag in (2, P - 1) if bits else ():
            require(Signed(program, values, flag).run() == expected, "nonbinary error")
            stats["nonbinary"] += 1
        for forced in alternatives(bits):
            try:
                Signed(program, values, P - 1, forced).run()
            except Invalid as err:
                require(str(err) == "failed RC", "unrelated rejection")
                stats["bad_hints"] += 1
            else:
                raise ValueError("unjustified flag")
    return expected, vm


def compare(a, b):
    stats = Counter()
    visited = set()
    panic = set()
    for i, (values, exhaustive) in enumerate(inputs(a.ex)):
        sample = not exhaustive or i % 251 == 0 or i <= 1
        before, vm0 = audit(a, values, sample, stats)
        after, vm1 = audit(b, values, sample, stats)
        require(before[:2] == after[:2], "observable changed")
        visited.update(vm1.visited)
        stats["pairs"] += 1
        stats["exhaustive"] += exhaustive
        stats["ok" if after[0] is None else "panic"] += 1
        if after[0] is not None:
            panic.add(after[0])
        stats["negative_results"] += sum(v > P // 2 for v in after[1])
        stats["rc_before"] += len(before[2])
        stats["rc_after"] += len(after[2])
        stats["steps_before"] += vm0.steps
        stats["steps_after"] += vm1.steps
    if any(b.elided):
        require(visited == set(b.code), "unvisited candidate path")
        require(len(panic) == (2 if b.has_rc else 0), "panic edges not exercised")
        stats["visited"] += len(visited)
    return stats
