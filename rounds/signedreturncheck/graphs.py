"""Typed reachability and relocation checks for both signed return revisions."""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "signedparamscheck"))
from routing import PANIC, branch_code, declarations, require, result, wide_hints

BOOL = "Enum<ut@core::bool, Struct<ut@Tuple>, Struct<ut@Tuple>>"
ORIGINAL = {
    "calc": ["select", "relay", "conditional"],
    "read": ["observed"],
    "quote": ["annual"],
    "maybe": ["unrestricted"],
}
PRIVATE = {
    "calc": ["relay", "conditional", "select"],
    "read": ["observed"],
    "quote": ["annual"],
    "maybe": [],
}


def tuple_result(types):
    names = ", ".join("core::integer::" + x for x in types)
    fields = ", ".join(types)
    return f"Enum<ut@core::panics::PanicResult::<(({names}),)>, Struct<ut@Tuple, Struct<ut@Tuple, {fields}>>, {PANIC}>"


def labels(kind, k):
    return {
        "index": "Index out of bounds",
        "high": f"i{k}_add Overflow",
        "low": f"i{k}_add Underflow",
        "overflow": f"i{k}_mul Overflow",
    }


class Program:
    flags = 0

    def __init__(self, name, raw, candidate):
        self.raw = raw
        self.name = name
        kind, w, k = name.split("_")
        self.kind = kind
        self.w = int(w)
        self.k = int(k)
        self.ex = self
        self.changed = candidate and kind != "maybe"
        self.has_rc = not self.changed
        self.words = raw["words"]
        self.code = branch_code(self.words)
        self.hints = wide_hints(raw["hints"])
        require(self.hints.keys() <= self.code.keys(), "hint boundary")
        self.blocks = {}
        self.calls = {}
        self.types = {}
        self.names = self.order()
        self.pc = {n: z[2] for n, z in zip(self.names, raw["entries"], strict=True)}
        self.role = {pc: n for n, pc in self.pc.items()}
        require(
            self.pc["entry"] == 0 and len(self.names) == len(self.role), "function map"
        )
        by_id = {
            uid: n for (uid, _, _), n in zip(raw["entries"], self.names, strict=True)
        }
        require(len(by_id) == len(self.names), "function ID collision")
        ends = list(self.role)[1:] + [len(self.words)]
        for (start, role), end, (params, out, ops) in zip(
            self.role.items(),
            ends,
            declarations(raw["sierra"], raw["entries"]),
            strict=True,
        ):
            require(start in self.code and start < end, "offset")
            require((params, out) == self.signature(role), "signature " + role)
            self.types[role] = (params, out)
            calls = []
            wordcode = self.words[start:end]
            local = []
            for pc, i in self.code.items():
                if not start <= pc < end:
                    continue
                local.append(i)
                if i.flags == 4356:
                    require(pc + i.imm in self.role, "call into body")
                    target = self.role[pc + i.imm]
                    calls.append(target)
                    wordcode[pc - start + 1] = target.removeprefix("private_")
                elif i.flags in (263, 518, 519, 2566):
                    require(
                        start <= pc + i.imm < end and pc + i.imm in self.code,
                        "branch leaves function",
                    )
            require(local[-1].flags == 8331, "missing return")
            from_sierra = [
                by_id[int(m[1])]
                for op in ops
                if (m := re.fullmatch(r"function_call<user@\[(\d+)\]>", op))
            ]
            require(calls == from_sierra == self.targets(role), "wrong call dispatch")
            self.calls[role] = calls
            hints = {
                pc - start: hint for pc, hint in self.hints.items() if start <= pc < end
            }
            self.blocks[role] = (wordcode, hints)
            if role in labels(kind, self.k):
                expected = labels(kind, self.k)[role]
                require(
                    [i.flags for i in local] == [18438, 4356, 8331]
                    and local[0].imm == int.from_bytes(expected.encode(), "big")
                    and not hints,
                    "panic payload",
                )
            if role == "entry":
                self.arithmetic(ops, hints)
            elif role != "payload" and role != "magnitude":
                require(not hints, "helper hint")
        if self.changed:
            for n in PRIVATE[kind]:
                require(
                    self.blocks["private_" + n] == self.blocks[n],
                    "changed helper representation",
                )

    def order(self):
        names = ["entry", *ORIGINAL[self.kind]]
        if self.kind == "maybe":
            return names + ["low", "high", "payload"]
        if self.changed:
            names += ["private_" + s for s in PRIVATE[self.kind]]
        elif self.k == 128:
            names.append("magnitude")
        if self.kind == "read":
            names.append("index")
        if self.has_rc:
            names.append("overflow")
        if self.kind == "read" or self.has_rc:
            names.append("payload")
        return names

    def targets(self, role):
        if role == "entry":
            if self.kind == "maybe":
                return ["unrestricted", "low", "high"]
            names = (
                ["relay", "conditional"]
                if self.kind == "calc"
                else ORIGINAL[self.kind].copy()
            )
            if self.changed:
                names = ["private_" + s for s in names]
            elif self.k == 128:
                names.append("magnitude")
            if self.kind == "read":
                names.append("index")
            if self.has_rc and self.k < 128:
                names.append("overflow")
            return names
        if role == "magnitude":
            return ["overflow"]
        if role in labels(self.kind, self.k):
            return ["payload"]
        return {"relay": ["select"], "private_relay": ["private_select"]}.get(role, [])

    def signature(self, role):
        x = f"i{self.w}"
        y = f"i{self.k}"
        arr = f"Array<{x}>"
        if role == "entry":
            params = {
                "calc": [x, x, BOOL, BOOL],
                "read": [x, BOOL, x],
                "quote": ["i16", "i32", "u8", "i32"],
                "maybe": [x, y, BOOL],
            }[self.kind]
            self.inputs = params
            answer = {
                "calc": result(self.k, 3),
                "read": tuple_result([y, y, x, "u32"]),
                "quote": result(self.k, 2),
                "maybe": result(self.k, 1),
            }[self.kind]
            return (
                (["RangeCheck"] + params, "RangeCheck, " + answer)
                if self.has_rc
                else (params, answer)
            )
        if role == "magnitude":
            return ["RangeCheck", "i128", "i128"], "RangeCheck, " + result(128, 1)
        if role == "payload":
            return ["felt252"], PANIC
        if role in labels(self.kind, self.k):
            return [], PANIC
        base = role.removeprefix("private_")
        args = {
            "relay": [x, BOOL],
            "select": [x, BOOL],
            "conditional": [x, x, BOOL, BOOL],
            "annual": ["i16", "i32", "u8"],
            "observed": [x, BOOL, arr],
            "unrestricted": [x, y, BOOL],
        }[base]
        h = 1 << (self.w - 1)
        value = f"BoundedInt<{-h}, {h - 1}>" if base != role else y
        return args, (arr + ", " if base == "observed" else "") + value

    def arithmetic(self, ops, hints):
        names = [
            op.split("<")[0]
            for op in ops
            if op.startswith(("bounded_int_", "downcast", "i"))
        ]
        expected = []
        if self.kind == "maybe":
            expected = [f"i{self.k}_overflowing_add_impl"]
        elif self.changed:
            expected = ["bounded_int_mul"]
        elif self.k < 128:
            expected = [f"i{self.k}_wide_mul", "downcast"]
        require(names == expected, "arithmetic operations")
        expected_hints = ["AllocSegment"] if self.kind == "read" else []
        if self.kind == "maybe" or self.has_rc and self.k < 128:
            expected_hints += ["TestLessThan"] * 2
        require([s[0] for s in hints.values()] == expected_hints, "caller hint shape")

    def compare(self, b):
        if self.kind == "maybe":
            require(self.raw == b.raw, "unrestricted control changed")
        for role in ORIGINAL[self.kind]:
            require(self.blocks[role] == b.blocks[role], "ordinary helper changed")
        if self.kind == "read":
            for role in ("index", "payload"):
                require(self.blocks[role] == b.blocks[role], "array panic changed")

    def body(self, role):
        start = self.pc[role]
        return self.words[start : start + len(self.blocks[role][0])]
