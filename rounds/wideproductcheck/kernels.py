"""Programs exposing core i128 multiplication or the exact checked consumer."""

from dataclasses import dataclass, replace
from itertools import product

K = 1 << 64


@dataclass(frozen=True)
class Case:
    kind: str
    inputs: tuple[str, ...]
    coefficient: int | None = None
    control: bool = False
    duplicate: bool = False
    accept_tail: bool = False

    @property
    def tail(self):
        return self.kind in ("basic", "coefficient") and not self.duplicate

    @property
    def flags(self):
        return int(self.kind == "select")

    @property
    def pair(self):
        return self.duplicate or self.kind in ("escape", "select", "repeat")

    @property
    def out(self):
        return "i128"

    @property
    def width(self):
        return 128

    @property
    def modes(self):
        return {
            "dot": ("mma", "a" if self.inputs[0] == "i64" else ""),
            "escape": ("ma", "a"),
            "repeat": ("m", ""),
            "select": ("mms", ""),
            "nested": ("mms", "ms" if self.inputs[0] == "i64" else ""),
            "mixed": ("mms", "ms"),
        }.get(
            self.kind,
            ("m", "m" if self.control or self.tail and not self.accept_tail else ""),
        )

    def paths(self):
        return [(0,), (1,)] if self.flags else [()]

    def source(self):
        args = [f"a{i}: {ty}" for i, ty in enumerate(self.inputs)]
        if self.flags:
            args.append("p: bool")
        body = []
        for i, t in enumerate(self.inputs):
            rhs = f"a{i}" + ("" if t == "i128" else ".into()")
            if i == 0 and self.flags:
                rhs = "if p { a0.into() } else { a1.into() }"
            body.append(f"let {'xyzt'[i]}: i128 = {rhs};")
        body.append(
            {
                "dot": "x * y + z * t",
                "escape": "let r = x * y; (r, r + z)",
                "repeat": "let r = x * x; (r, r)",
                "select": "let r = x * y; (r, r - 7 * x)",
                "nested": "let r = x * y; r * z - r",
                "mixed": "let r = x * y; z * x - r",
                "coefficient": f"x * {self.coefficient}",
            }.get(self.kind, "x * y")
        )
        if self.duplicate:
            body[-1] = "let r = " + body[-1] + "; (r, r)"
        ret = "(i128, i128)" if self.pair else "i128"
        return (
            f"pub fn run({', '.join(args)}) -> {ret} {{\n    "
            + "\n    ".join(body)
            + "\n}\n"
        )


def expected(ex, args, flags, op):
    x = args[0]
    if ex.kind == "coefficient":
        r = op(x, "m", ex.coefficient)
        return (r, r) if ex.duplicate else (r,)
    if ex.kind == "repeat":
        p = op(x, "m", x)
        return p, p
    y = args[1]
    if flags and not flags[0]:
        x = y
    p = op(x, "m", y)
    match ex.kind:
        case "dot":
            return (op(p, "a", op(args[2], "m", args[3])),)
        case "escape":
            return p, op(p, "a", args[2])
        case "select":
            return p, op(p, "s", op(7, "m", x))
        case "nested":
            return (op(op(p, "m", args[2]), "s", p),)
        case "mixed":
            return (op(op(args[2], "m", x), "s", p),)
        case _:
            return (p, p) if ex.duplicate else (p,)


def examples():
    out = {}
    for a, b in product((8, 16, 32, 64), repeat=2):
        out[f"pair_{a}_{b}"] = Case("basic", (f"i{a}", f"i{b}"))
    for w in (32, 64):
        ty = f"i{w}"
        for kind, n in [("repeat", 1), ("dot", 4), ("nested", 3), ("select", 2)]:
            out[f"{kind}_{w}"] = Case(kind, (ty,) * n)
        out[f"escape_{w}"] = Case("escape", (ty, ty, "i128"))
    out.update(
        unsigned_left=Case("basic", ("u64", "i64")),
        unsigned_right=Case("basic", ("i64", "u64")),
        mixed=Case("mixed", ("i64", "i64", "i128")),
        min=Case("coefficient", ("i64",), K),
        neg=Case("coefficient", ("i64",), -K + 1),
        overflow=Case("coefficient", ("i64",), -K, True),
        underflow=Case("coefficient", ("i64",), K + 1, True),
        unsigned_both=Case("basic", ("u64", "u64"), control=True),
        full=Case("basic", ("i128", "i128"), control=True),
    )
    out.update(
        {
            "observe_" + name: replace(ex, duplicate=True)
            for name, ex in out.items()
            if ex.tail
        }
    )
    return out
