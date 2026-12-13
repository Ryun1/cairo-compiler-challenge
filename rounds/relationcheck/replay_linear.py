"""Compare typed source arithmetic against both exact call traces."""

from collections import Counter
from itertools import product
from random import Random

from plan import W, label, pattern, require

# isort: split
from machine import Machine, Ptr
from wide_vm import Invalid, P, Wide


class Execution(Wide):
    def __init__(self, image, params, truth=1, force=()):
        super().__init__(image, params, truth)
        self.force = force
        self.log = None
        self.writes = []

    def hint(self, spec):
        if self.pc == self.image.log_site:
            require(
                self.log is None and spec[0] == "AllocSegment", "unexpected allocation"
            )
            self.log = {}
            self.witnesses.append((self.pc, spec[0]))
            self.put(self.expression(spec[1]), Ptr("log", 0))
        else:
            super().hint(spec)

    def indirect(self, base, off, dest):
        ptr = self.read(base)
        if not isinstance(ptr, Ptr) or ptr.seg != "log":
            return Machine.indirect(self, base, off, dest)
        require(self.log is not None and ptr.shift(off) == Ptr("log", 0), "log address")
        require(
            dest in self.stack and not self.writes,
            "unexpected log read or duplicate write",
        )
        self.log[0] = self.read(dest)
        self.writes.append(self.log[0])

    def step(self):
        i = self.image.code[self.pc]
        if i.flags != 1031:
            return super().step()
        require(self.steps < 300 and 0 < i.imm <= 128, "bad AP advance")
        self.steps += 1
        self.visited.add(self.pc)
        if self.pc in self.image.hints:
            self.hint(self.image.hints[self.pc])
        self.ap += i.imm
        self.pc += i.length
        return True

    def run(self):
        while self.step():
            pass
        require(
            self.fp == 0 and not self.reads and not self.debits, "unexpected effect"
        )
        n = self.image.n
        rc, tag, *vals = [self.read(self.ap + i) for i in range(-2 - n, 0)]
        require(rc == Ptr("rc", self.rc + len(self.checks)), "RC return")
        require((self.log is not None) == bool(self.writes), "empty log allocation")
        if tag == 1:
            require(
                vals == [0] * (n - 2) + [Ptr("panic", 0), Ptr("panic", 1)]
                and type(self.panic) is int,
                "panic frame",
            )
            return self.panic, (), tuple(self.writes), tuple(self.checks)
        require(tag == 0 and not self.allocated and self.panic is None, "success frame")
        return None, tuple(vals), tuple(self.writes), tuple(self.checks)


def oracle(image, args):
    words = list(args[:3])
    h = 1 << (image.w - 1)
    require(all(-h <= v < h for v in words), "invalid signed input")
    seq = pattern(image.kind, args[-1])
    checks = []
    bits = []
    log = []
    for i, (left, op, right) in enumerate(seq):
        z = words[left] + words[right] if op == "+" else words[left] - words[right]
        ok = -h <= z < h
        if i < image.keep:
            bits.append(ok)
            if not ok:
                high = z >= h
                bits.append(high)
                checks.append(z - h if high else z + W + h)
                msg = int.from_bytes(label(image.w, op, high).encode(), "big")
                return (msg, (), tuple(log), tuple(checks)), bits, (i, high)
            checks.append(z + h)
            if image.w < 128:
                checks.append(z + W - h)
        else:
            require(ok, "unsafe cancellation")
        words.append(z)
        if image.flags and i == 0:
            log.append(z % P)
    out = (words[4], words[5], words[3]) if image.flags else words[3:]
    return (None, tuple(x % P for x in out), tuple(log), tuple(checks)), bits, None


def alternatives(bits):
    for i, ok in enumerate(bits):
        prefix = (True,) * i
        if not ok:
            yield prefix + (True,)
            yield prefix + (False, not bits[i + 1])
            break
        yield prefix + (False, False)
        yield prefix + (False, True)


def values(image):
    h = 1 << (image.w - 1)
    grid = (-h, 1 - h, -1, 0, 1, h - 2, h - 1)
    for flags in ((0,), (1,)) if image.flags else ((),):
        yield (12, -4, 9) + flags
        for row in product(grid, repeat=3):
            yield row + flags
        rng = Random(0xC0DA)
        for _ in range(40):
            yield tuple(rng.randint(-h, h - 1) for _ in range(3)) + flags


def verify(a, b):
    counts = Counter()
    paths = set()
    seen = set()
    sample = None
    for i, row in enumerate(values(a)):
        pair = []
        for arm, f in zip("AB", (a, b), strict=True):
            expected, bits, stop = oracle(f, row)
            vm = Execution(f, row)
            got = vm.run()
            require(got == expected and vm.bits == bits, "output, log, RC or flags")
            if i < 3 or i % 73 == 0:
                require(Execution(f, row, P - 1).run() == expected, "nonbinary branch")
                counts["nonbinary"] += 1
                for choices in alternatives(bits):
                    try:
                        Execution(f, row, P - 1, choices).run()
                    except Invalid as err:
                        require(str(err) == "failed RC", "unrelated failure")
                        counts["bad_flags"] += 1
                    else:
                        raise ValueError("incorrect branch accepted")
            counts["steps_" + arm] += vm.steps
            counts["rc_" + arm] += len(vm.checks)
            pair.append((got, vm, stop))
        (old, left, early), (new, right, last) = pair
        require(old[:3] == new[:3] and early == last, "observable drift")
        seen.update(right.visited)
        if not i:
            sample = (left.steps, right.steps, len(left.checks), len(right.checks))
        counts["pairs"] += 1
        counts["negative_cells"] += sum(v > P // 2 for v in new[1])
        if new[2]:
            counts["logged"] += 1
        if last is not None:
            counts["panic"] += 1
            counts["first" if last[0] == 0 else "later"] += 1
            counts["high" if last[1] else "low"] += 1
            if new[2]:
                counts["panic_after_log"] += 1
            paths.add(last)
    require({(0, True), (0, False)} <= paths, "missing first failure")
    if b.flags:
        require(
            {(1, True), (1, False)} <= paths and counts["panic_after_log"],
            "missing joined failure",
        )
    if b.kind == "negative":
        require((1, True) in paths, "negated minimum")
    counts["failure_edges"] += len(paths)
    counts["visited"] += len(seen)
    counts["instructions"] += len(b.code)
    return counts, sample
