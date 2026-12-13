"""Standalone programs and the expected expression on each boolean path."""

from dataclasses import dataclass
from itertools import combinations, product
from typing import NamedTuple

SELECT = "let z = if p { x - y } else { x + y };"


class Shape(NamedTuple):
    body: str
    pair: bool
    before: int
    after: int


SHAPES = {
    "simple": Shape(f"{SELECT} z + x", False, 1, 0),
    "nested": Shape(
        SELECT + " let w = if q { z + x } else { z - y }; (w, z - w)", True, 3, 0
    ),
    "literal": Shape(
        SELECT + " let w = if q { z + x } else { -111 }; (z, w - y)", True, 2, 0
    ),
    "parallel": Shape(
        SELECT + " let w = if q { y - x } else { y }; (z, w - z)", True, 1, 0
    ),
    "both": Shape(
        "let (z,w) = if p { (x - y, y) } else { (x + y, x) }; (z + w, w - z)",
        True,
        2,
        0,
    ),
    "mixed": Shape("let z = if p { x - y } else { y - x }; (z, y + z)", True, 1, 0),
    "left": Shape(SELECT + " let r = z + x; (r, r + c)", True, 2, 1),
    "right": Shape(SELECT + " let r = z - x; c - r", False, 2, 1),
    "unsafe": Shape("let z = if p { x - y } else { c }; z + x", False, 1, 1),
}


@dataclass(frozen=True)
class Case:
    kind: str
    inputs: tuple[str, ...]
    width: int
    high: bool = False
    extra: int = 0

    @property
    def out(self):
        return f"i{self.width}"

    @property
    def constant(self):
        gap = 2 ** (self.width - 1) - 2 ** (int(self.inputs[0][1:]) - 1) + self.extra
        return gap if self.high else -gap

    @property
    def shape(self):
        if self.kind == "limit":
            return Shape(
                f"let z = if p {{ {self.constant} }} else {{ x }}; z + x",
                False,
                1,
                self.extra,
            )
        return SHAPES[self.kind]

    @property
    def pair(self):
        return self.shape.pair

    @property
    def flags(self):
        return 2 if "if q" in self.shape.body else 1

    def paths(self):
        return product((0, 1), repeat=self.flags)

    def source(self):
        n = self.out
        params = [f"a{i}: {ty}" for i, ty in enumerate(self.inputs)]
        params.extend(f"{flag}: bool" for flag in "pq"[: self.flags])
        body = []
        for i, ty in enumerate(self.inputs):
            v = f"a{i}" + ("" if ty == n else ".into()")
            body.append(f"let {'xyc'[i]}: {n} = {v};")
        body.append(self.shape.body)
        result = f"({n}, {n})" if self.pair else n
        return (
            f"pub fn run({', '.join(params)}) -> {result} {{\n    "
            + "\n    ".join(body)
            + "\n}\n"
        )


def expected(case, args, flags, bounded, checked):
    """Calculate from typed values or build an expected expression tree."""
    x = args[0]
    p = flags[0]
    q = len(flags) > 1 and flags[1]
    k = case.kind
    if k == "limit":
        z = case.constant if p else x
        return ((checked if case.extra else bounded)(z, "+", x),)
    y = args[1]
    if k == "unsafe":
        return (checked(x - y if p else args[2], "+", x),)
    if k == "mixed":
        z = x - y if p else y - x
        return (z, bounded(y, "+", z))
    z = x - y if p else x + y
    if k == "simple":
        return (bounded(z, "+", x),)
    if k == "nested":
        w = bounded(z, "+", x) if q else bounded(z, "-", y)
        return w, bounded(z, "-", w)
    if k == "literal":
        w = bounded(z, "+", x) if q else -111
        return z, bounded(w, "-", y)
    if k == "parallel":
        w = y - x if q else y
        return z, bounded(w, "-", z)
    if k == "both":
        w = y if p else x
        return bounded(z, "+", w), bounded(w, "-", z)
    if k == "left":
        r = bounded(z, "+", x)
        return r, checked(r, "+", args[2])
    if k == "right":
        r = bounded(z, "-", x)
        return (checked(args[2], "-", r),)
    raise ValueError(k)


def examples():
    cases = {}
    for a, b in combinations((8, 16, 32, 64, 128), 2):
        for kind in ("simple", "nested"):
            cases[f"{kind}_{a}_{b}"] = Case(kind, (f"i{a}",) * 2, b)
    for a, b in [(8, 16), (64, 128)]:
        xs = (f"i{a}",) * 2
        for kind in ("literal", "parallel", "both"):
            cases[f"{kind}_{b}"] = Case(kind, xs, b)
        cases[f"mixed_{b}"] = Case("mixed", (f"i{a}", f"u{a}"), b)
        for kind in ("left", "right", "unsafe"):
            cases[f"{kind}_{b}"] = Case(kind, xs + (f"i{b}",), b)
        for high in (False, True):
            for extra in (0, 1):
                cases[f"limit_{b}_{int(high)}_{extra}"] = Case(
                    "limit", (f"i{a}",), b, high, extra
                )
    return cases
