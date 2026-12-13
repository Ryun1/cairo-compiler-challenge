"""Typed signature, retained arithmetic and actual assembler witness checks."""

import re

from callers import LITERALS, PANIC, PRODUCTS, WIDE
from routing import PANIC as PAYLOAD
from routing import declarations, result

# isort: split
from evaluate import P, Ptr, Signed, W
from wide_vm import branch_code, require, wide_hints

BOOL = "Enum<ut@core::bool, Struct<ut@Tuple>, Struct<ut@Tuple>>"
ORIGINAL = ("inc", "dec")


def pair(width, tagged):
    data = f"Struct<ut@Tuple, i{width}, {BOOL}>"
    if tagged:
        ty = f"(core::integer::i{width}, core::bool)"
        return f"Enum<ut@core::panics::PanicResult::<({ty},)>, Struct<ut@Tuple, {data}>, {PAYLOAD}>"
    return data


class Case:
    def __init__(self, key):
        self.kind, width = key.split("_")
        self.w = w = int(width)
        self.h = h = 1 << (w - 1)
        self.product = self.kind in PRODUCTS
        self.arity = 3 if self.kind == "shared" else 4 if self.product else 1
        self.pair = self.kind not in PANIC
        self.tagged = self.product or not self.pair
        self.arg = w // 2 if self.product or self.kind in WIDE else w
        self.n = 1 << (self.arg - 1)
        self.op, literal = LITERALS.get(
            self.kind,
            {
                "plus": ("add", -1),
                "minus": ("sub", -1),
                "credit": ("add", h - self.n + 1),
                "debit": ("sub", h - self.n + 1),
            }.get(self.kind, ("add", 0)),
        )
        self.bias = literal if self.op == "add" else -literal
        self.upper = self.product or self.bias > 0
        self.limit = h if self.upper else -h - 1
        self.changed = self.kind not in ORIGINAL and abs(literal) != 2

    def value(self, row):
        if self.product:
            x, y, u, *vs = row
            return x * y + u * (vs[0] if vs else y)
        return row[0] + self.bias

    def message(self, high):
        reason = "Overflow" if high else "Underflow"
        return f"i{self.w}_{self.op} {reason}"


class Image:
    def __init__(self, ex, raw, after):
        self.ex = ex
        self.words = raw["words"]
        self.code = branch_code(self.words)
        self.hints = wide_hints(raw["hints"])
        self.has_rc = not (ex.kind in ORIGINAL or (after and ex.changed))
        self.length = 2 + int(ex.tagged) + int(self.has_rc)
        entries = raw["entries"]
        require(entries[0][1:] == [0, 0], "wrong entry offset")
        (args, out, ops), *helpers = declarations(raw["sierra"], entries)
        want = pair(ex.w, ex.tagged) if ex.pair else result(ex.w, 1)
        require(
            args == ["RangeCheck"] * self.has_rc + [f"i{ex.arg}"] * ex.arity,
            "wrong input types",
        )
        require(
            out == ("RangeCheck, " if self.has_rc else "") + want, "wrong output types"
        )
        require(
            all("RangeCheck" not in xs for xs, _, _ in helpers),
            "unexpected helper implicit",
        )
        ordinary = [
            s for s in ops if re.fullmatch(r"i\d+_overflowing_(add|sub)_impl", s)
        ]
        trims = [s for s in ops if s.startswith("bounded_int_trim_")]
        self.jnz = [pc for pc, i in self.code.items() if i.flags == 518]
        self.sites = [pc for pc, i in self.code.items() if i.flags == 2566]
        if self.has_rc:
            require(
                not self.jnz
                and not trims
                and ordinary == [f"i{ex.w}_overflowing_{ex.op}_impl"],
                "unexpected ordinary path",
            )
        else:
            suffix = "max" if ex.upper else "min"
            require(
                len(self.jnz) == 1
                and not ordinary
                and len(trims) == 1
                and trims[0].startswith(f"bounded_int_trim_{suffix}<"),
                "wrong trim",
            )
        self.payload = len(self.words) - 7 if not ex.pair else len(self.words)
        require(len(self.sites) == 2 * int(self.has_rc), "unexpected probes")
        expected = {}
        if self.has_rc:
            a, b = self.sites
            require(b == a + 2, "wrong probe successor")
            expected[a] = (
                "TestLessThan",
                ("sum", ("read", ("cell", "AP", -1)), ("imm", ex.h)),
                ("imm", 2 * ex.h),
                ("cell", "AP", 0),
            )
            expected[b] = (
                "TestLessThan",
                ("read", ("cell", "AP", -2)),
                ("imm", W),
                ("cell", "AP", 0),
            )
        if not ex.pair:
            expected[self.payload] = ("AllocSegment", ("cell", "AP", 0))
        require(self.hints == expected, "hint operands or PCs")


class Frame(Signed):
    def run(self):
        if self.image.ex.tagged:
            return super().run()
        while self.step():
            pass
        require(
            self.fp == 0 and not self.debits and not self.reads and not self.allocated,
            "effects",
        )
        if self.image.has_rc:
            require(
                self.read(self.ap - 3) == Ptr("rc", self.rc + len(self.checks)),
                "RC pointer",
            )
        else:
            require(not self.checks, "RC writes")
        return (
            None,
            (self.read(self.ap - 2), self.read(self.ap - 1)),
            tuple(self.checks),
        )


def model(image, row):
    ex = image.ex
    z, h = ex.value(row), ex.h
    ok = -h <= z < h
    high = z >= h
    flags = []
    rc = []
    if image.has_rc:
        flags = [ok]
        if ok:
            rc.append(z + h)
            if ex.w < 128:
                rc.append(z + W - h)
        else:
            flags.append(high)
            rc.append(z - h if high else z + W + h)
    else:
        require(ok or z == ex.limit, "untrimmed outlier")
    if ex.pair:
        wrapped = (z + h) % (2 * h) - h
        result = (None, (wrapped % P, int(not ok)), tuple(rc))
    elif ok:
        reached = row[0] * row[1] if ex.kind == "restore" else z
        result = (None, (reached % P,), tuple(rc))
    else:
        result = (int.from_bytes(ex.message(high).encode(), "big"), (), tuple(rc))
    return result, flags
