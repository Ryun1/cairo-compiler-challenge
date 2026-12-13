"""Static entry shape and fixed checked prefix per function."""

import re

from examples_linear import PATTERNS

# isort: split
from routing import PANIC, branch_code, declarations, require, result, wide_hints
from wide_vm import W

BOOL = "Enum<ut@core::bool, Struct<ut@Tuple>, Struct<ut@Tuple>>"
KEEP = {
    "refund": 1,
    "returning": 1,
    "reverse": 1,
    "grouped": 3,
    "commuted": 3,
    "overlap": 3,
    "duplicates": 2,
    "restored": 2,
    "observed": 2,
}


def label(width, op, high):
    return f"i{width}_{'add' if op == '+' else 'sub'} {'Overflow' if high else 'Underflow'}"


def pattern(kind, flag):
    if kind == "observed":
        return ((0, "-", 1), (3 if flag else 2, "+", 1), (3, "+", 1))
    return PATTERNS[kind]


class Flow:
    def __init__(self, key, raw, candidate):
        self.key = key
        self.raw = raw
        self.kind, width = key.split("_")
        self.w = int(width)
        self.has_rc = True
        self.flags = int(self.kind == "observed")
        self.ex = self
        self.n = len(pattern(self.kind, 0))
        self.keep = KEEP.get(self.kind, self.n) if candidate else self.n
        self.words = raw["words"]
        self.code = branch_code(self.words)
        self.hints = wide_hints(raw["hints"])
        self.log_site = len(self.words)
        self.payload = len(self.words) - 7
        require(self.hints.keys() <= self.code.keys(), "hint alignment")
        self.validate()

    def validate(self):
        entries = self.raw["entries"]
        typed = list(declarations(self.raw["sierra"], entries))
        seq = pattern(self.kind, 0)[: self.keep]
        ty = f"i{self.w}"
        lhs = ["RangeCheck"] + [ty] * 3 + [BOOL] * self.flags
        require(
            typed[0][:2] == (lhs, "RangeCheck, " + result(self.w, self.n)), "entry ABI"
        )
        expected = [
            f"{ty}_overflowing_{'add' if op == '+' else 'sub'}_impl" for _, op, _ in seq
        ]
        require(
            [o for o in typed[0][2] if "overflowing_" in o] == expected,
            "retained checks",
        )
        labels = {label(self.w, op, high) for _, op, _ in seq for high in (False, True)}
        if self.flags:
            labels.add("Index out of bounds")
        require(
            len(entries) == len(labels) + 2
            and entries[0][2] == 0
            and entries[-1][2] == self.payload,
            "helper count",
        )
        by_id = {u: pc for u, _, pc in entries}
        require(len(by_id) == len(entries), "ambiguous entry")
        for j, ((_, _, start), end, (args, ret, ops)) in enumerate(
            zip(
                entries,
                [r[2] for r in entries[1:]] + [len(self.words)],
                typed,
                strict=True,
            )
        ):
            require(start in self.code and start < end, "function boundary")
            calls = []
            for pc, i in self.code.items():
                if not start <= pc < end:
                    continue
                if i.flags == 4356:
                    calls.append(pc + i.imm)
                if i.flags in (263, 518, 519, 2566):
                    require(
                        start <= pc + i.imm < end and pc + i.imm in self.code,
                        "branch target",
                    )
            named = [
                by_id[int(m[1])]
                for op in ops
                if (m := re.fullmatch(r"function_call<user@\[(\d+)\]>", op))
            ]
            require(calls == named, "Sierra dispatch")
            if j == 0:
                continue
            require(ret == PANIC, "panic output")
            if start == self.payload:
                require(args == ["felt252"] and not calls, "payload ABI")
            else:
                require(
                    not args and calls == [self.payload] and end - start == 5,
                    "panic helper",
                )
                matches = [
                    s
                    for s in labels
                    if int.from_bytes(s.encode(), "big") == self.words[start + 1]
                ]
                require(len(matches) == 1, "panic message")
                labels.remove(matches[0])
        require(not labels, "missing panic message")
        self.check_hints()

    def check_hints(self):
        sites = [pc for pc, i in self.code.items() if i.flags == 2566]
        require(len(sites) == 2 * self.keep, "predicate count")
        dst = ("cell", "AP", 0)

        def read(n):
            return ("read", ("cell", "AP", n))

        alloc = ("AllocSegment", dst)
        want = {self.payload: alloc}
        if self.flags:
            [self.log_site] = [
                pc for pc, s in self.hints.items() if s == alloc and pc != self.payload
            ]
            want[self.log_site] = alloc
        for lo, hi in zip(sites[::2], sites[1::2], strict=True):
            require(hi == lo + 2, "predicate adjacency")
            want[lo] = (
                "TestLessThan",
                ("sum", read(-1), ("imm", 1 << (self.w - 1))),
                ("imm", 1 << self.w),
                dst,
            )
            want[hi] = ("TestLessThan", read(-2), ("imm", W), dst)
        require(self.hints == want, "hint operands")
