"""Emit small typed kernels and independently derive the erasable prefixes."""

from dataclasses import dataclass
from itertools import combinations

WIDTHS = (8, 16, 32, 64, 128)


def bounds(ty):
    w = int(ty[1:])
    if ty.startswith("i"):
        return -(1 << (w - 1)), (1 << (w - 1)) - 1
    return 0, (1 << w) - 1


def operate(a, op, b):
    if op not in ("+", "-"):
        raise ValueError(op)
    return a + b if op == "+" else a - b


@dataclass(frozen=True)
class Example:
    inputs: tuple[str, ...]
    width: int
    operations: tuple[tuple[str | int, str, str | int], ...]
    pair: bool = False

    @property
    def out(self):
        return f"i{self.width}"

    def source(self):
        args, body = [], []
        for i, ty in enumerate(self.inputs):
            args.append(f"a{i}: {ty}")
            val = f"a{i}" + ("" if ty == self.out else ".into()")
            body.append(f"let x{i}: {self.out} = {val};")
        for i, (lhs, op, rhs) in enumerate(self.operations):
            body.append(f"let y{i}: {self.out} = {lhs} {op} {rhs};")
        result = f"y{len(self.operations) - 1}"
        ret = self.out
        if self.pair:
            ret = f"({ret}, {ret})"
            result = f"(y0, {result})"
        body.append(result)
        lines = "\n    ".join(body)
        return f"pub fn run({', '.join(args)}) -> {ret} {{\n    {lines}\n}}\n"

    def intervals(self):
        env = {f"x{i}": bounds(t) for i, t in enumerate(self.inputs)}
        lo, hi = bounds(self.out)
        results = []
        for i, (lhs, op, rhs) in enumerate(self.operations):
            a = env.get(lhs, (lhs, lhs))
            b = env.get(rhs, (rhs, rhs))
            values = [operate(x, op, y) for x in a for y in b]
            low, high = min(values), max(values)
            env[f"y{i}"] = (max(low, lo), min(high, hi))
            results.append((low, high))
        return results

    def erasable(self):
        lo, hi = bounds(self.out)
        return tuple(lo <= a and b <= hi for a, b in self.intervals())


def examples():
    out = {}
    for a, b in combinations(WIDTHS, 2):
        for op, name in [("+", "add"), ("-", "sub")]:
            out[f"{name}_{a}_{b}"] = Example((f"i{a}",) * 2, b, (("x0", op, "x1"),))
    for a, b in [(8, 16), (64, 128)]:
        gap = 2 ** (b - 1) - 2 ** (a - 1)
        for extra in (0, 1):
            k = gap + extra
            endpoints = {
                "add_hi": ("x0", "+", k),
                "add_lo": (-k, "+", "x0"),
                "sub_lo": ("x0", "-", k),
                "sub_hi": ("x0", "-", -k),
                "left_lo": (-k - 1, "-", "x0"),
                "left_hi": (k - 1, "-", "x0"),
            }
            for name, expr in endpoints.items():
                out[f"{name}_{b}_{extra}"] = Example((f"i{a}",), b, (expr,))
    for a, b in [(8, 16), (64, 128)]:
        pair = (f"i{a}",) * 2
        mixed = pair + (f"i{b}",)
        out[f"escape_left_{b}"] = Example(
            mixed, b, (("x0", "-", "x1"), ("y0", "+", "x2")), True
        )
        out[f"escape_right_{b}"] = Example(
            mixed, b, (("x0", "+", "x1"), ("x2", "-", "y0"))
        )
        out[f"unsigned_left_{b}"] = Example((f"u{a}", f"i{a}"), b, (("x0", "-", "x1"),))
        out[f"unsigned_right_{b}"] = Example(
            (f"i{a}", f"u{a}"), b, (("x0", "+", "x1"),)
        )
        out[f"unsafe_{b}"] = Example((f"i{b}",) * 2, b, (("x0", "-", "x1"),))
    out["total"] = Example(
        ("i16",) * 4, 64, (("x0", "+", "x1"), ("y0", "-", "x2"), ("y1", "+", "x3"))
    )
    out["reuse"] = Example(
        ("i8", "i16", "u8"),
        32,
        (("x0", "-", "x1"), ("y0", "+", "x2"), ("y0", "-", "y1")),
        True,
    )
    return out
