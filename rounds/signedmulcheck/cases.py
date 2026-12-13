"""Typed signed multiplication, checked suffixes and live wide results."""

from dataclasses import dataclass
from itertools import combinations


@dataclass(frozen=True)
class Case:
    kind: str
    a: int
    width: int
    k: int | None = None

    @property
    def out(self):
        return f"i{self.width}"

    @property
    def pair(self):
        return self.kind in ("wide", "select", "escape", "live")

    @property
    def flags(self):
        return int(self.kind == "select")

    @property
    def inputs(self):
        t = f"i{self.a}"
        if self.kind == "mixed":
            return t, f"u{self.a}"
        if self.kind == "coefficient":
            return (t,)
        if self.kind in ("escape", "live"):
            return (t, t, self.out)
        if self.kind in ("dot", "weighted"):
            return (t,) * 4
        return (t, t)

    @property
    def retained(self):
        return (
            self.kind in ("escape", "live")
            or self.kind == "dot"
            and self.width == self.a * 2
        )

    @property
    def control(self):
        return (
            self.kind in ("unsupported", "full")
            or self.kind == "coefficient"
            and self.k in (-(1 << self.a), (1 << self.a) + 1)
        )

    @property
    def operations(self):
        return {
            "select": "mms",
            "dot": "mma",
            "escape": "ma",
            "live": "ma",
            "weighted": "mmsmams",
        }.get(self.kind, "m")

    def checks(self, candidate):
        if not candidate or self.control:
            return self.operations
        return "a" if self.retained else ""

    def paths(self):
        return [(0,), (1,)] if self.flags else [()]

    def source(self):
        n = self.out
        args = [f"a{i}: {ty}" for i, ty in enumerate(self.inputs)]
        body = []
        if self.flags:
            args.append("p: bool")
        for i, ty in enumerate(self.inputs):
            rhs = f"a{i}" + ("" if ty == n else ".into()")
            if self.flags and i == 0:
                rhs = "if p { a0.into() } else { a1.into() }"
            body.append(f"let {'xyzt'[i]}: {n} = {rhs};")
        imports = ""
        result = f"({n}, {n})" if self.pair else n
        if self.kind in ("wide", "live"):
            wide = f"i{self.width * 2}"
            imports = "use core::num::traits::WideMul;\n"
            body.extend(
                [
                    f"let w: {wide} = x.wide_mul(y);",
                    f"let r: {n} = w.try_into().unwrap();",
                ]
            )
            body.append("(r, w)" if self.kind == "wide" else "(r + z, w)")
            result = f"({n}, {wide})"
        else:
            body.append(
                {
                    "coefficient": f"{self.k} * x"
                    if self.k and self.k < 0
                    else f"x * {self.k}",
                    "dot": "x * y + z * t",
                    "select": "let r = x * y; (r, r - 7 * x)",
                    "weighted": "x * y - z * t + 3 * z - 5 * x",
                    "escape": "let r = x * y; (r, r + z)",
                }.get(self.kind, "x * y")
            )
        return (
            imports
            + f"pub fn run({', '.join(args)}) -> {result} {{\n    "
            + "\n    ".join(body)
            + "\n}\n"
        )


def expected(case, args, flags, op):
    x = args[0]
    if case.kind == "coefficient":
        return (op(x, "m", case.k),)
    y = args[1]
    if flags and not flags[0]:
        x = y
    v = op(x, "m", y)
    match case.kind:
        case "wide":
            return v, v
        case "select":
            return v, op(v, "s", op(x, "m", 7))
        case "escape":
            return v, op(v, "a", args[2])
        case "live":
            return op(v, "a", args[2]), v
        case "dot":
            return (op(v, "a", op(args[2], "m", args[3])),)
        case "weighted":
            z, t = args[2:]
            r = op(v, "s", op(z, "m", t))
            r = op(r, "a", op(z, "m", 3))
            return (op(r, "s", op(x, "m", 5)),)
        case _:
            return (v,)


def examples():
    cases = {}
    for a, b in combinations((8, 16, 32, 64), 2):
        for kind in ("basic", "dot"):
            cases[f"{kind}_{a}_{b}"] = Case(kind, a, b)
    for a in (8, 16, 32):
        b = 2 * a
        for kind in ("mixed", "wide", "select", "escape", "live"):
            cases[f"{kind}_{b}"] = Case(kind, a, b)
        for title, k in [
            ("bottom", 2**a),
            ("positive", 2**a + 1),
            ("negative", -(2**a)),
            ("top", 1 - 2**a),
        ]:
            cases[f"{title}_{b}"] = Case("coefficient", a, b, k)
        cases[f"full_{b}"] = Case("full", b, b)
    cases["weighted"] = Case("weighted", 16, 64)
    cases["unsupported"] = Case("unsupported", 64, 128)
    return cases
