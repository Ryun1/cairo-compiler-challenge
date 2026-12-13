"""Typed entry, signed check and hint layout for each invoice."""

from invoices import CONTROL, SPINES

# isort: split
from plan import BOOL, W
from routing import branch_code, declarations, require, result, wide_hints


class Bill:
    has_rc = True

    def __init__(self, key, raw, after):
        self.ex = self
        self.kind, w, n = key.split("_")
        self.w, self.n = int(w), int(n)
        self.debit = self.kind == "debit"
        self.pair = self.kind == "live"
        self.wrap = self.kind == "wrap"
        self.spine = self.kind in SPINES
        self.changed = after and self.kind not in CONTROL
        self.count = self.n if self.spine else 3 if self.kind == "reuse" else 2
        self.terms = self.count * (2 if self.kind == "shared" else 1)
        self.keep = 1 if self.changed else self.count
        self.h = 1 << (self.w - 1)
        self.m = (1 << (self.w // 2)) - 1
        self.source = ("i" if self.kind == "signed" else "u") + str(self.w // 2)
        self.words = raw["words"]
        self.code = branch_code(self.words)
        self.hints = wide_hints(raw["hints"])
        self.payload = len(self.words) - (0 if self.wrap else 7)
        self.zero = [pc for pc, i in self.code.items() if i.flags == 518]
        self.sites = [pc for pc, i in self.code.items() if i.flags == 2566]
        require(len(self.zero) == int(self.kind == "pause"), "wrong pause control")
        require(len(self.sites) == 2 * self.keep, "guard count")
        entries = raw["entries"]
        require(entries[0][1:] == [0, 0], "wrong entry")
        (args, out, ops), *helpers = declarations(raw["sierra"], entries)
        ty = f"i{self.w}"
        want = (
            f"Struct<ut@Tuple, {ty}, {BOOL}>"
            if self.wrap
            else result(self.w, 1 + int(self.pair))
        )
        require(
            args == ["RangeCheck", ty] + [self.source] * self.n
            and out == "RangeCheck, " + want,
            "signature drift",
        )
        require(
            len(helpers)
            == (
                0
                if self.wrap
                else 5
                if self.kind == "mixed"
                else 4
                if self.kind == "pause"
                else 3
            ),
            "helper count",
        )
        if not self.wrap:
            require(entries[-1][2] == self.payload, "payload location")
        expect = []
        for j in range(self.keep):
            op = "sub" if self.debit or j and self.kind == "mixed" else "add"
            expect.append(f"{ty}_overflowing_{op}_impl")
        require([s for s in ops if "_overflowing_" in s] == expect, "wrong operators")
        bounded = [s for s in ops if s.startswith("bounded_int_add<")]
        require(
            len(bounded) == self.count - self.keep + int(self.kind == "shared"),
            "subtotal size",
        )
        require(
            not any(s.startswith("felt252_") for s in ops),
            "unexpected field arithmetic",
        )
        want = {}
        dst = ("cell", "AP", 0)
        if not self.wrap:
            want[self.payload] = ("AllocSegment", dst)
        for lo, hi in zip(self.sites[::2], self.sites[1::2], strict=True):
            require(hi == lo + 2, "test adjacency")
            want[lo] = (
                "TestLessThan",
                ("sum", ("read", ("cell", "AP", -1)), ("imm", self.h)),
                ("imm", 2 * self.h),
                dst,
            )
            want[hi] = ("TestLessThan", ("read", ("cell", "AP", -2)), ("imm", W), dst)
        require(
            want == self.hints and want.keys() <= self.code.keys(),
            "wrong witness schema",
        )
