"""Exercise each reachable first failure, recomputing signed results independently."""

import copy
import itertools
import random
from collections import Counter

from images_drift import W, require

# isort: split
from evaluate import Invalid, P, Ptr, Signed, alternatives
from plan import label
from routing import branch_code


class VM(Signed):
    def step(self):
        op = self.image.code[self.pc]
        if op.flags != 1031:
            return super().step()
        require(0 < op.imm <= 128 and self.steps < 300, "unexpected AP movement")
        self.steps += 1
        self.visited.add(self.pc)
        if self.pc in self.image.hints:
            self.hint(self.image.hints[self.pc])
        self.ap += op.imm
        self.pc += op.length
        return True

    def run(self):
        if not self.image.wrap:
            return super().run()
        while self.step():
            pass
        require(
            self.fp == 0 and not self.debits and not self.reads and not self.allocated,
            "wrapped effects",
        )
        require(
            self.read(self.ap - 3) == Ptr("rc", self.rc + len(self.checks)),
            "wrong cursor",
        )
        return (
            None,
            (self.read(self.ap - 2), self.read(self.ap - 1)),
            tuple(self.checks),
        )


def model(f, row):
    base, *terms = row
    kind = f.kind
    h = f.h
    require(-h <= base < h and len(terms) == f.n, "invalid base")
    offset = (f.m + 1) // 2 if kind == "signed" else 0
    require(all(0 <= a + offset <= f.m for a in terms), "invalid invoice")
    if kind == "shared":
        terms = [sum(terms)] * 2
    if kind == "reuse":
        terms.append(terms[0])
    if kind == "repeat":
        terms.append(base + terms[0])
    if f.changed:
        require(0 <= sum(terms) < h, "subtotal did not fit")
        terms = [sum(terms)]
    z = base
    rc = []
    bits = []
    trace = []

    def panic(msg, stop):
        return (int.from_bytes(msg.encode(), "big"), (), tuple(rc)), bits, stop

    for j, amount in enumerate(terms):
        sub = f.debit or (j and kind == "mixed")
        z = z - amount if sub else z + amount
        ok = -h <= z < h
        bits.append(ok)
        if not ok:
            high = z >= h
            bits.append(high)
            rc.append(z - h if high else W + h + z)
            if f.wrap:
                value = (z + h) % (2 * h) - h
                return (None, (value % P, 1), tuple(rc)), bits, j
            return panic(label(f.w, "-" if sub else "+", high), j)
        rc.append(z + h)
        if f.w < 128:
            rc.append(W - h + z)
        trace.append(z % P)
        if j == 0 and kind == "pause" and z == 0:
            return panic("pause", "pause")
    values = tuple(trace) if f.pair else (z % P, 0) if f.wrap else (z % P,)
    return (None, values, tuple(rc)), bits, None


def cases(f):
    n, m, h = f.n, f.m, f.h
    bases = (-h, 1 - h, -1, 0, 1, h - 2, h - 1)
    if f.spine:
        sign = -1 if f.debit else 1
        limit = -h if f.debit else h - 1
        for j in range(n):
            yield (limit - sign * j, *([1] * n))
            cells = [0] * n
            cells[j] = m
            yield (limit, *cells)
            yield (limit - sign * m, *cells)
        terms = [(0,) * n, (1,) * n, (m,) * n, tuple(range(n)), tuple(range(n, 0, -1))]
    else:
        vals = (0, 1, 2, m - 1, m)
        if f.kind == "signed":
            low = -(m + 1) // 2
            vals = (low, low + 1, -1, 0, 1, -low - 2, -low - 1)
        terms = list(itertools.product(vals, repeat=n))
    for b, items in itertools.product(bases, terms):
        yield (b, *items)
    rng = random.Random(5133 + n + f.w)
    for _ in range(64):
        offset = (m + 1) // 2 if f.kind == "signed" else 0
        items = [rng.randint(0, m) - offset for _ in range(n)]
        yield (rng.randint(-h, h - 1), *items)
        if f.spine:
            yield (limit - sign * sum(items), *items)
            yield (limit - sign * sum(items) + sign, *items)


def bad_input(f):
    # Replace an unsigned source with the opening signed pivot in the
    # first generated bounded add. The trace must change immediately.
    pc, first = next(iter(f.code.items()))
    require(first.flags == 18474, "missing initial add")
    words = f.words.copy()
    words[pc] += (-3 - f.n - first.lhs) << 16
    edited = copy.copy(f)
    edited.code = branch_code(words)
    row = (7, *range(1, f.n + 1))
    require(VM(edited, row).run()[:2] != model(f, row)[0][:2], "extra pivot admitted")


def compare(a, b):
    paths = set()
    visited = set()
    forced = set()
    samples = {}
    totals = Counter(images=1, words_A=len(a.words), words_B=len(b.words))
    for row in cases(a):
        result = []
        for arm, f in zip("AB", (a, b), strict=True):
            expected, bits, stop = model(f, row)
            vm = VM(f, row)
            require(vm.run() == expected and vm.bits == bits, "result, RC or witness")
            if arm == "B":
                visited.update(vm.visited)
            mark = (arm, tuple(bits))
            if mark not in forced:
                forced.add(mark)
                require(VM(f, row, P - 1).run() == expected, "nonbinary comparison")
                totals["nonbinary"] += 1
                for bad in alternatives(bits):
                    try:
                        VM(f, row, P - 1, bad).run()
                    except Invalid as err:
                        require(str(err) == "failed RC", "unrelated fault")
                        totals["bad_witness"] += 1
                    else:
                        raise ValueError("incorrect branch admitted")
            result.append((expected, stop, vm))
        (x, first, left), (y, last, right) = result
        require(x[:2] == y[:2], "result or payload drift")
        require((first is None) == (last is None), "stop drift")
        if not b.changed:
            require(first == last, "changed failure position")
        paths.add(first)
        samples.setdefault(first, (left.steps, right.steps, len(x[2]), len(y[2])))
        totals["pairs"] += 1
        totals["failure" if first is not None else "returned"] += 1
        if left.steps < right.steps:
            totals["slower"] += 1
            if first is None:
                totals["slower_success"] += 1
        if x[0] is not None:
            totals["panics"] += 1
    if a.spine:
        require(paths == {None, *range(a.n)}, "missed failure position")
    if a.kind == "pause":
        require("pause" in paths, "pause not observed")
    if b.changed:
        bad_input(b)
        totals["extra_pivot_edit"] += 1
    totals.update(visited=len(visited), instructions=len(b.code))
    return totals, samples
