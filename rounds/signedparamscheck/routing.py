"""Correlate the typed declarations and emitted code at each call boundary."""

import re
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "wideproductcheck"))
from wide_vm import branch_code, require, wide_hints

PANIC = "Struct<ut@Tuple, Struct<ut@core::panics::Panic>, Array<felt252>>"
MESSAGES = (
    "add Underflow",
    "add Overflow",
    "sub Underflow",
    "sub Overflow",
    "mul Overflow",
)


def result(width, n):
    names = ", ".join([f"core::integer::i{width}"] * n)
    fields = ", ".join([f"i{width}"] * n)
    if n > 1:
        names = f"({names})"
        fields = f"Struct<ut@Tuple, {fields}>"
    return f"Enum<ut@core::panics::PanicResult::<({names},)>, Struct<ut@Tuple, {fields}>, {PANIC}>"


def ordered(kind, width, variant):
    names = ["apply", "terms"]
    if kind in ("root", "control"):
        names.reverse()
    if kind == "mixed":
        names.insert(1, "original")
    if variant and kind != "root":
        names.append("special")
    if width == 128:
        names.append("magnitude")
    names.extend(MESSAGES[:-1])
    if variant and kind == "root" and width == 128:
        names.append("special")
    names.append(MESSAGES[-1])
    if variant and kind == "root" and width != 128:
        names.append("special")
    return names + ["payload"]


def declarations(text, entries):
    table = dict(
        re.findall(r"^type \[(\d+)\] = (.+?) \[storable: .*\];$", text, re.MULTILINE)
    )
    funcs = dict(re.findall(r"^libfunc \[(\d+)\] = (.+);$", text, re.MULTILINE))
    heads = re.findall(r"^\[(\d+)\]@F(\d+)\((.*?)\) -> \((.*?)\);$", text, re.MULTILINE)
    blocks = re.split(r"^F\d+:$", text, flags=re.MULTILINE)[1:]

    def expand(v):
        return re.sub(r"\[(\d+)\]", lambda m: expand(table[m[1]]), v)

    count = 0
    for i, ((uid, ix, lhs, rhs), body, (sid, n, _)) in enumerate(
        zip(heads, blocks, entries, strict=True)
    ):
        require((int(uid), int(ix), count) == (sid, i, n), "wrong Sierra entry")
        slots = re.findall(r"\[(\d+)\]: \[(\d+)\]", lhs)
        require(
            lhs == ", ".join(f"[{j}]: [{t}]" for j, (_, t) in enumerate(slots)),
            "parameter order",
        )
        ops = [funcs[k] for k in re.findall(r"^\[(\d+)\]\(", body, re.MULTILINE)]
        count += len(ops) + len(re.findall(r"^return\(", body, re.MULTILINE))
        yield [expand(table[t]) for _, t in slots], expand(rhs), ops


@dataclass(frozen=True)
class Function:
    start: int
    end: int
    argc: int
    rc: bool
    widths: tuple
    body: list
    hints: dict
    calls: list
    targets: list
    ops: list

    def canonical(self):
        words = self.body.copy()
        for site, name in zip(self.calls, self.targets, strict=True):
            words[site - self.start + 1] = name
        return words, self.hints


class Image:
    flags = 0

    def __init__(self, name, raw, entries, candidate):
        self.raw = raw
        self.ex = self
        self.words = raw["words"]
        self.code = branch_code(self.words)
        self.hints = wide_hints(raw["hints"])
        require(self.hints.keys() <= self.code.keys(), "hint boundary")
        kind, k = name.split("_")
        self.kind = kind
        self.width = int(k)
        self.variant = candidate and kind != "control"
        self.partial = kind in ("half", "single")
        w = self.width // (2 if self.partial else 4)
        self.widths = (self.width if kind == "single" else w, w, w, w)
        names = ordered(kind, self.width, self.variant)
        self.roles = {uid: n for (uid, _, _), n in zip(entries, names, strict=True)}
        self.entry = {pc: n for (_, _, pc), n in zip(entries, names, strict=True)}
        require(
            len(self.roles) == len(self.entry) == len(names) and entries[0][2] == 0,
            "entry collision",
        )
        ends = list(self.entry)[1:] + [len(self.words)]
        self.blocks = {}
        self.mask = {}
        for (start, role), end, (types, out, ops) in zip(
            self.entry.items(), ends, declarations(raw["sierra"], entries), strict=True
        ):
            require(start < end and start in self.code, "bad function boundary")
            rc, widths, want, ret = self.signature(role)
            prefix = ["RangeCheck"] if rc else []
            require(
                types == prefix + want and out == ", ".join(prefix + [ret]),
                f"ABI for {role}",
            )
            calls = []
            code = []
            for pc, i in self.code.items():
                if not start <= pc < end:
                    continue
                code.append(i)
                if i.flags == 4356:
                    require(pc + i.imm in self.entry, "non-entry call")
                    calls.append(pc)
                if i.flags in (263, 518, 2566):
                    require(
                        start <= pc + i.imm < end and pc + i.imm in self.code,
                        "branch leaves function",
                    )
            require(code[-1].flags == 8331, "implicit fallthrough")
            targets = [self.entry[pc + self.code[pc].imm] for pc in calls]
            named = [
                self.roles[int(m[1])]
                for op in ops
                if (m := re.fullmatch(r"function_call<user@\[(\d+)\]>", op))
            ]
            require(targets == named, "Sierra and CASM call targets differ")
            hints = {
                pc - start: value
                for pc, value in self.hints.items()
                if start <= pc < end
            }
            f = Function(
                start,
                end,
                len(types),
                rc,
                widths,
                self.words[start:end],
                hints,
                calls,
                targets,
                ops,
            )
            self.blocks[role] = f
            if role in ("apply", "original"):
                self.wrapper(f, role, code)
            elif role in MESSAGES:
                label = int.from_bytes(f"i{k}_{role}".encode(), "big")
                require(
                    [i.flags for i in code] == [18438, 4356, 8331]
                    and code[0].imm == label
                    and targets == ["payload"]
                    and not hints,
                    "panic dispatch",
                )
            elif role in ("terms", "special"):
                self.operations(role, f)

    def signature(self, role):
        if role in MESSAGES:
            return False, (), [], PANIC
        if role == "payload":
            return False, (), ["felt252"], PANIC
        if role == "magnitude":
            return True, (128, 128), ["i128", "i128"], result(128, 1)
        narrow = role in ("apply", "special")
        widths = self.widths if narrow else (self.width,) * 4
        rc = not (narrow and self.variant and not self.partial)
        return rc, widths, [f"i{k}" for k in widths], result(self.width, 6)

    def wrapper(self, f, role, code):
        target = "special" if self.variant and role == "apply" else "terms"
        require(
            f.targets == [target] and not f.hints and len(code) == f.argc + 2,
            "wrong wrapper",
        )
        require([i.flags for i in code[-2:]] == [4356, 8331], "call and return")
        for j, i in enumerate(code[:-2]):
            require(
                (i.flags, i.dst, i.lhs, i.rhs) == (18442, 0, -1, j - 2 - f.argc),
                "frame argument changed",
            )

    def operations(self, role, f):
        # One token for each arithmetic result. Uppercase denotes a retained check.
        tokens = []
        for op in f.ops:
            key = op.split("<")[0]
            if key.startswith("bounded_int_"):
                tokens.append({"mul": "m", "add": "a", "sub": "s"}[key[12:]])
            elif key == "downcast":
                tokens.append("M")
            elif key == f"i{self.width}_overflowing_add_impl":
                tokens.append("A")
            elif key == f"i{self.width}_overflowing_sub_impl":
                tokens.append("S")
            elif (
                m := re.fullmatch(r"function_call<user@\[(\d+)\]>", op)
            ) and self.roles[int(m[1])] == "magnitude":
                tokens.append("M")
        narrow = "mmsaaammsmms" + ("mmsmamma" if self.width == 128 else "saa")
        if role == "terms":
            model = narrow.upper()
        elif self.kind == "half":
            model = narrow[:-4] + "AmmA" if self.width == 128 else narrow[:-2] + "AA"
        elif self.kind == "single":
            model = "MmSAAAmMSmMS" + ("MmSmAMmA" if self.width == 128 else "SAA")
        else:
            model = narrow
        require("".join(tokens) == model, "checked arithmetic order")
        require(not f.hints or f.rc, "hints in pure path")
        require(
            len(f.hints)
            == 2 * sum(t in "AS" or (t == "M" and self.width != 128) for t in model),
            "arithmetic hint count",
        )
        self.mask[role] = model

    def compare(self, other):
        require(
            not self.variant
            and set(other.blocks) - set(self.blocks)
            == ({"special"} if other.variant else set()),
            "function set",
        )
        for name, old in self.blocks.items():
            if name == "apply" and other.variant:
                continue
            require(
                old.canonical() == other.blocks[name].canonical(),
                "relocated change to " + name,
            )
        if not other.variant:
            require(self.raw == other.raw, "control drift")
