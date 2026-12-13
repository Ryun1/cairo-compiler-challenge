"""Guard check counts and per-function bindings for residual synthesis."""

import re

from source_pairs import CONTROL, PRODUCTS, arguments, operations

# isort: split
from plan import BOOL, W, label
from routing import PANIC, branch_code, declarations, require, result, wide_hints


class Pair:
    n = 3
    has_rc = True

    def __init__(self, key, raw, after):
        self.ex = self
        self.key = key
        self.kind, width = key.split("_")
        self.w = int(width)
        self.widths = arguments(self.kind, self.w)
        self.product = self.kind in PRODUCTS
        self.logged = self.kind in ("logged", "deferred")
        self.flags = int(self.kind in ("selected", "fence", "join"))
        self.changed = after and self.kind not in CONTROL
        self.keep = 3 - int(self.changed)
        self.words = raw["words"]
        self.code = branch_code(self.words)
        self.hints = wide_hints(raw["hints"])
        self.payload = len(self.words) - 7
        self.log_site = len(self.words)
        require(self.hints.keys() <= self.code.keys(), "hint alignment")
        entries = raw["entries"]
        (args, out, ops), *helpers = declarations(raw["sierra"], entries)
        typed = ["RangeCheck"] + [f"i{w}" for w in self.widths] + [BOOL] * self.flags
        require(
            args == typed and out == "RangeCheck, " + result(self.w, self.n),
            "argument/result drift",
        )
        seq = operations(self.kind, 0)[: self.keep]
        expected = [
            f"i{self.w}_overflowing_{'add' if op == '+' else 'sub'}_impl"
            for _, op, _ in seq
        ]
        require(
            [o for o in ops if "_overflowing_" in o] == expected, "wrong prefix " + key
        )
        bounded = [o.split("<")[0] for o in ops if o.startswith("bounded_int_")]
        require(
            bounded.count("bounded_int_mul") >= 2 * int(self.product),
            "missing products",
        )
        synthesized = [
            o for o in bounded if o in ("bounded_int_add", "bounded_int_sub")
        ]
        if self.changed:
            kind = "add" if self.kind in ("sum", "add", "double") else "sub"
            require(synthesized == ["bounded_int_" + kind], "wrong reconstruction")
        else:
            require(not synthesized, "unexpected arithmetic")
        require(
            entries[0][1:] == [0, 0] and entries[-1][2] == self.payload, "wrong entries"
        )
        labels = {label(self.w, op, high) for _, op, _ in seq for high in (True, False)}
        if self.logged:
            labels.add("Index out of bounds")
        if self.kind == "fence":
            labels.add("blocked")
        targets = {u: pc for u, _, pc in entries}
        require(len(targets) == len(entries) == len(labels) + 2, "helper count")
        for i, (_, _, start) in enumerate(entries):
            end = entries[i + 1][2] if i + 1 < len(entries) else len(self.words)
            require(start in self.code and start < end, "entry boundary")
            calls = []
            for pc, insn in self.code.items():
                if start <= pc < end:
                    if insn.flags == 4356:
                        calls.append(pc + insn.imm)
                    if insn.flags in (263, 518, 519, 2566):
                        require(start <= pc + insn.imm < end, "jump across functions")
            if i:
                lhs, rhs, ops = helpers[i - 1]
                require(rhs == PANIC, "wrong helper type")
                if start == self.payload:
                    require(lhs == ["felt252"] and not calls, "payload shape")
                else:
                    require(
                        not lhs and calls == [self.payload] and end - start == 5,
                        "helper shape",
                    )
                    msg = [
                        s
                        for s in labels
                        if int.from_bytes(s.encode(), "big") == self.words[start + 1]
                    ]
                    require(len(msg) == 1, "wrong panic label")
                    labels.remove(msg[0])
            expected = [
                targets[int(m[1])]
                for op in ops
                if (m := re.fullmatch(r"function_call<user@\[(\d+)\]>", op))
            ]
            require(calls == expected, "wrong target")
        require(not labels, "missing labels")
        self.sites = [pc for pc, i in self.code.items() if i.flags == 2566]
        require(len(self.sites) == 2 * self.keep, "test count")
        dst = ("cell", "AP", 0)
        alloc = ("AllocSegment", dst)
        want = {self.payload: alloc}
        if self.logged:
            (self.log_site,) = [
                pc for pc, h in self.hints.items() if h == alloc and pc != self.payload
            ]
            want[self.log_site] = alloc
        for a, b in zip(self.sites[::2], self.sites[1::2], strict=True):
            require(b == a + 2, "predicate adjacency")
            want[a] = (
                "TestLessThan",
                ("sum", ("read", ("cell", "AP", -1)), ("imm", 1 << (self.w - 1))),
                ("imm", 1 << self.w),
                dst,
            )
            want[b] = ("TestLessThan", ("read", ("cell", "AP", -2)), ("imm", W), dst)
        require(want == self.hints, "hint operands")
