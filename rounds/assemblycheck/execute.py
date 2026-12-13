"""Closed typed first-entry differential checker for arithmetic and small helper graphs."""

import itertools
import random
import re

from corpus import declarations, require

# isort: split
from machine import Machine, P, Ptr
from plan import BOOL
from routing import PANIC, branch_code
from wide_vm import Wide, wide_hints


def signature(raw):
    args, out, _ = next(declarations(raw["sierra"], raw["entries"]))
    rc = args[0] == "RangeCheck"
    if rc:
        args = args[1:]
        require(out.startswith("RangeCheck, "), "missing RC return")
        out = out.removeprefix("RangeCheck, ")
    tagged = out.startswith("Enum<ut@core::panics::PanicResult")
    if tagged:
        head = out.split(">", 1)[0]
        slots = re.findall(r"core::integer::[iu]\d+|core::bool", head)
        names = [
            t.removeprefix("core::integer::") if t != "core::bool" else BOOL
            for t in slots
        ]
        fields = (
            "Struct<ut@Tuple, " + ", ".join(names) + ">" if len(names) > 1 else names[0]
        )
        root = "(" + ", ".join(slots) + ")" if len(slots) > 1 else slots[0]
        expect = f"Enum<ut@core::panics::PanicResult::<({root},)>, Struct<ut@Tuple, {fields}>, {PANIC}>"
    else:
        signed = re.match(r"Struct<ut@Tuple, (i\d+), ", out)
        require(signed is not None, "unknown direct result")
        names = [signed[1], BOOL]
        expect = f"Struct<ut@Tuple, {signed[1]}, {BOOL}>"
    require(out == expect, "unrecognized result layout")
    return rc, args, names, tagged


def bounds(t):
    if t == BOOL:
        return 0, 1
    require(re.fullmatch(r"[iu](?:8|16|32|64|128)", t), "unsupported cell type")
    n = 1 << int(t[1:])
    return (0, n - 1) if t[0] == "u" else (-n // 2, n // 2 - 1)


class Root:
    flags = 0

    def __init__(self, raw):
        self.ex = self
        require(
            raw["entries"][0][1:] == [0, 0], "first function does not start at zero"
        )
        self.has_rc, self.args, self.result, self.tagged = signature(raw)
        self.abi = self.args, self.result, self.tagged
        self.width = max(2, len(self.result))
        self.code = branch_code(raw["words"])
        self.hints = wide_hints(raw["hints"])
        require(self.hints.keys() <= self.code.keys(), "hint outside code")


class Call(Wide):
    def __init__(self, root, args, truth=1):
        for t, x in zip(root.args, args, strict=True):
            lo, hi = bounds(t)
            require(lo <= x <= hi, "typed argument")
        super().__init__(root, args, truth)
        self.segments = {}
        # Extend the direct interpreter's fuel for full magnitude helpers.
        # The input segment remains empty. No such access is valid.
        self.terms = range(48)

    def hint(self, spec):
        if spec[0] != "AllocSegment":
            return super().hint(spec)
        require(spec[1] == ("cell", "AP", 0), "unknown allocation")
        name = f"segment{len(self.segments)}"
        self.segments[name] = []
        self.put(self.ap, Ptr(name, 0))
        self.witnesses.append((self.pc, spec[0]))

    def indirect(self, base, off, dest):
        ptr = self.read(base)
        require(isinstance(ptr, Ptr), "invalid segment base")
        if ptr.seg == "rc":
            return Machine.indirect(self, base, off, dest)
        require(ptr.seg in self.segments, "unknown segment")
        data = self.segments[ptr.seg]
        slot = ptr.off + off
        require(0 <= slot <= len(data), "nonsequential heap access")
        if slot == len(data):
            x = self.read(dest)
            require(type(x) is int, "unsupported nested heap")
            data.append(x)
        else:
            self.put(dest, data[slot])

    def step(self):
        i = self.image.code[self.pc]
        if i.flags not in (519, 1031):
            return Machine.step(self)
        require(self.steps < 3400, "fuel")
        self.steps += 1
        self.visited.add(self.pc)
        if self.pc in self.image.hints:
            self.hint(self.image.hints[self.pc])
        if i.flags == 519:
            cond = self.read(self.fp + i.dst)
            require(type(cond) is int and 0 <= cond < P, "wrong FP selector")
            self.pc += i.imm if cond else i.length
        else:
            require(0 < i.imm <= 4096, "unknown AP movement")
            self.ap += i.imm
            self.pc += i.length
        return True

    def run(self):
        f = self.image
        while self.step():
            pass
        require(
            not self.fp and not self.debits and not self.reads, "unexpected effects"
        )
        start = self.ap - f.width - int(f.tagged)
        if f.has_rc:
            require(
                self.read(start - 1) == Ptr("rc", self.rc + len(self.checks)), "bad RC"
            )
        else:
            require(not self.checks, "untyped RC")
        tag = self.read(start) if f.tagged else 0
        cells = [self.read(self.ap + i) for i in range(-f.width, 0)]
        panic = None
        if tag == 1:
            p, q = cells[-2:]
            require(
                isinstance(p, Ptr)
                and q == p.shift(1)
                and p.seg in self.segments
                and p.off == 0,
                "bad panic frame",
            )
            require(cells[:-2] == [0] * (f.width - 2), "bad panic padding")
            (panic,) = self.segments.pop(p.seg)
            cells = []
        else:
            require(tag == 0, "unknown discriminant")
            if len(f.result) == 1:
                require(cells.pop(0) == 0, "scalar padding")
            for t, x in zip(f.result, cells, strict=True):
                lo, hi = bounds(t)
                require(
                    type(x) is int and (0 <= x <= hi or P + lo <= x < P),
                    "result outside source type",
                )
        return panic, tuple(cells), tuple(map(tuple, self.segments.values()))


def samples(root, seed, dense=False):
    domains = [bounds(t) for t in root.args]
    ranges = [
        sorted({a, b, max(a, b - 1), min(a + 1, b), 0, 1, max(a, -1)})
        for a, b in domains
    ]

    def rows():
        for idx in (0, -1, 1, -2):
            yield tuple(v[idx] for v in ranges)
            yield tuple(
                v[idx if i % 2 == 0 else -1 - idx] for i, v in enumerate(ranges)
            )
        yield (0,) * len(ranges)
        yield (1,) * len(ranges)
        for i, vals in enumerate(ranges):
            for x in (vals[0], vals[-1]):
                yield tuple(x if i == j else 1 for j in range(len(ranges)))
        if dense and len(ranges) <= 4:
            yield from itertools.product(*ranges)
        rng = random.Random(int(seed[:16], 16))
        for _ in range(48 if dense else 12):
            yield tuple(rng.randint(a, b) for a, b in domains)

    return list(dict.fromkeys(rows()))
