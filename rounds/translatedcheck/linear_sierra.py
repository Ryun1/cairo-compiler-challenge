"""Restricted symbolic evaluator for forward-only integer Sierra methods.

Invocations consume SSA arguments. Jump renames, wrapped arithmetic results,
tuple/tag packing and even the shared panic helpers are interpreted from
numeric Sierra. Named Sierra supplies the public method to ordinal binding.
Well-typed programs from the release Sierra compiler are a precondition.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from layouts import Layout, Module, ensure, ids

RC = object()


@dataclass(frozen=True)
class Tag:
    index: int
    payload: object


@dataclass(frozen=True)
class Choice:
    test: str
    yes: object
    no: object


def variables(text):
    items = ids(text)
    ensure(", ".join(f"[{x}]" for x in items) == text, "malformed variables")
    return items


def instruction(line, ops):
    if m := re.fullmatch(r"return\((.*?)\);", line):
        return "return", variables(m[1]), []
    m = re.fullmatch(r"\[(\d+)\]\((.*?)\) (.*);", line)
    ensure(m, "bad Sierra statement " + line)
    name, used, tail = m.groups()
    if tail.startswith("-> "):
        tail = "fallthrough" + tail[3:]
    else:
        ensure(tail.startswith("{ ") and tail.endswith(" }"), "malformed branch")
        tail = tail[2:-2]
    edges = re.findall(r"(fallthrough|F\d+_B\d+)\(([^)]*)\)", tail)
    ensure(
        edges and tail == " ".join(f"{k}({v})" for k, v in edges), "malformed outputs"
    )
    return ops[name], variables(used), [(k, variables(v)) for k, v in edges]


class Linear:
    def __init__(self, raw, ty, *, both_tags=True):
        self.both_tags = both_tags
        self.abi = Module(raw)
        self.ty = ty
        self.tb = self.abi.types
        self.code = []
        self.entries = {}
        self.limits = {}
        ops = {}
        section = None
        for line in raw["sierra"].splitlines():
            if not line or line.startswith("type "):
                continue
            if m := re.fullmatch(r"libfunc \[(\d+)\] = (.*);", line):
                ensure(m[1] not in ops, "duplicate libfunc")
                ops[m[1]] = m[2]
                continue
            if re.match(r"^\[\d+\]@F", line):
                continue
            if m := re.fullmatch(r"(F\d+)(_B\d+)?:", line):
                ensure(line[:-1] not in self.entries, "duplicate target")
                if not m[2]:
                    section = m[1]
                ensure(section == m[1], "invalid label group")
                self.entries[line[:-1]] = len(self.code)
                continue
            ensure(section is not None, "code without function")
            self.code.append(instruction(line, ops))
            self.limits[section] = len(self.code)
        self.fns = {}
        for ident, n, params, _ in self.abi.decls:
            names = tuple(re.findall(r"\[(\d+)\]: \[\d+\]", params))
            ensure(
                ident not in self.fns and len(ids(params)) == 2 * len(names),
                "malformed function",
            )
            self.fns[ident] = (f"F{n}", names)
        self.visited = set()

    def root(self, qualified, arguments):
        iface = self.abi.function(qualified)
        ty = Layout(self.ty)
        ensure(
            iface.inputs == (ty,) * len(arguments)
            and iface.tagged
            and not iface.metered,
            "unexpected ABI",
        )
        ensure(iface.result == Layout("struct:Tuple", (ty, ty)), "expected pair result")
        ident = self.abi.decls[iface.ordinal][0]
        return self.invoke(ident, (RC, *arguments), 0)

    def invoke(self, ident, args, depth):
        ensure(depth <= 3, "recursive call")
        label, names = self.fns[ident]
        return self.walk(
            self.entries[label],
            self.limits[label],
            dict(zip(names, args, strict=True)),
            depth,
        )

    def walk(self, pc, limit, env, depth):
        ensure(pc < limit, "escaped function")
        self.visited.add(pc)
        op, used, edges = self.code[pc]
        args = tuple(env.pop(i) for i in used)

        def advance(arm, results):
            label, out = edges[arm]
            target = pc + 1 if label == "fallthrough" else self.entries[label]
            ensure(pc < target < limit, "backward or external branch")
            after = env.copy()
            for k, v in zip(out, results, strict=True):
                ensure(k not in after, "overwritten live value")
                after[k] = v
            return self.walk(target, limit, after, depth)

        def only(*values):
            ensure(len(edges) == 1, "extra branch")
            return advance(0, values)

        if op == "return":
            ensure(not env, "unconsumed input")
            return args
        if op in ("branch_align", "jump"):
            ensure(not args, "jump arguments")
            return only()
        if op.startswith(("store_temp<", "rename<")):
            (v,) = args
            return only(v)
        if op.startswith("drop<"):
            (v,) = args
            ensure(v is not RC, "dropped range check")
            return only()
        if op.startswith("dup<"):
            (v,) = args
            ensure(v is not RC, "duplicated range check")
            return only(v, v)
        if op.startswith("struct_construct<"):
            return only(args)
        if m := re.fullmatch(r"enum_init<\[(\d+)\], ([01])>", op):
            (v,) = args
            ensure(
                self.tb[m[1]].startswith(
                    ("Enum<ut@core::bool,", "Enum<ut@core::panics::PanicResult::")
                ),
                "unknown tag",
            )
            return only(Tag(int(m[2]), v))
        if op == "bool_not_impl" or op.startswith("enum_match_v2<"):
            (v,) = args
            ensure(isinstance(v, Tag) and v.payload == (), "not a bool")
            if op == "bool_not_impl":
                return only(Tag(1 - v.index, ()))
            ensure(len(edges) == 2, "invalid enum")
            if self.both_tags:
                # Include syntactic successors even when the known boolean
                # excludes one of them. Lean must prove the constant test.
                return Choice(f"{v.index}=0", advance(0, ((),)), advance(1, ((),)))
            return advance(v.index, ((),))
        if m := re.fullmatch(r"function_call<user@\[(\d+)\]>", op):
            result = self.invoke(m[1], args, depth + 1)
            ensure(isinstance(result, tuple), "branching callee")
            return only(*result)
        if m := re.fullmatch(r"const_as_immediate<\[(\d+)\]>", op):
            c = re.fullmatch(r"Const<\[(\d+)\], (\d+)>", self.tb[m[1]])
            ensure(not args and c and self.tb[c[1]] == "felt252", "not a message")
            return only(int(c[2]))
        if op.startswith("array_new<"):
            ensure(not args, "array arguments")
            return only([])
        if op.startswith("array_append<"):
            arr, v = args
            ensure(isinstance(arr, list) and type(v) is int, "unknown array")
            return only([*arr, v])
        prefix = self.ty + "_"
        ensure(op.startswith(prefix), "unsupported operation " + op)
        kind = op[len(prefix) :]
        if kind == "eq":
            x, y = args
            ensure(len(edges) == 2, "eq arity")
            return Choice(f"{x}≠{y}", advance(0, ()), advance(1, ()))
        cursor, x, y = args
        ensure(
            cursor is RC and isinstance(x, str) and isinstance(y, str),
            "arithmetic input",
        )
        signed = self.ty.startswith("i")
        width = "(hi-lo+1)"
        if kind == "diff" or kind == "overflowing_sub":
            ensure(len(edges) == 2 and (kind == "diff") == signed, "difference arity")
            return Choice(
                f"{x}≥{y}",
                advance(0, (RC, f"({x}-{y})")),
                advance(1, (RC, f"({x}-{y}+{width})")),
            )
        if kind == "overflowing_add":
            ensure(len(edges) == 2 and not signed, "addition arity")
            return Choice(
                f"{x}+{y}≤hi",
                advance(0, (RC, f"({x}+{y})")),
                advance(1, (RC, f"({x}+{y}-{width})")),
            )
        ensure(
            signed
            and len(edges) == 3
            and kind in ("overflowing_add_impl", "overflowing_sub_impl"),
            "unsupported signed op " + kind,
        )
        z = f"({x}{'+' if 'add' in kind else '-'}{y})"
        return Choice(
            f"{z}<lo",
            advance(1, (RC, f"({z}+{width})")),
            Choice(f"{z}>hi", advance(2, (RC, f"({z}-{width})")), advance(0, (RC, z))),
        )


def tag_name(ty, value):
    """Retain full core type identity, abstracting only over the checked width."""
    text = value.to_bytes((value.bit_length() + 7) // 8, "big").decode("ascii")
    if text.startswith(ty + "_"):
        stem = text[len(ty) + 1 :]
        ensure(
            stem in {"add Overflow", "add Underflow", "sub Underflow", "sub Overflow"},
            "bad core label",
        )
        return stem
    ensure(re.fullmatch(r"[a-z]+", text), "unsupported payload")
    return text


def render(ty, result):
    if isinstance(result, Choice):
        left, n = render(ty, result.yes)
        right, m = render(ty, result.no)
        return f"(if {result.test} then {left} else {right})", n + m
    rc, item = result
    ensure(rc is RC and isinstance(item, Tag), "unexpected result")
    if item.index == 1:
        unit, (word,) = item.payload
        ensure(unit == () and type(word) is int, "bad panic")
        return f'.panic "{tag_name(ty, word)}"', 1
    ((x, y),) = item.payload
    ensure(isinstance(x, str) and isinstance(y, str), "non-integer output")
    return f".pair {x} {y}", 1
