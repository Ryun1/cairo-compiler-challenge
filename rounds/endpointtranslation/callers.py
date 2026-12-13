"""Typed signed endpoint callers for source-to-word validation."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "relationcheck"))
import collect

__all__ = ["HERE", "LITERALS", "PANIC", "PRODUCTS", "WIDE", "collect", "sources"]

TRAITS = "use core::num::traits::Overflowing"
LITERALS = {
    "inc": ("add", 1),
    "dec": ("sub", 1),
    "addneg": ("add", -1),
    "subneg": ("sub", -1),
    "addtwo": ("add", 2),
    "subtwo": ("sub", 2),
    "addnegtwo": ("add", -2),
    "subnegtwo": ("sub", -2),
}
PRODUCTS = {
    "dot": "(x * y).overflowing_add(u * v)",
    "shared": "(x * y).overflowing_add(y * u)",
    "checked": "x * y + u * v",
    "restore": "x * y + u * v - u * v",
}
WIDE = ("credit", "debit")
PANIC = ("plus", "minus", "checked", "restore")


def typed_sources(w):
    out = {}
    t, s = f"i{w}", f"i{w // 2}"
    pair = f"({t}, bool)"

    def add(name, params, body, method=None, pre=""):
        header = "" if method is None else f"{TRAITS}{method.title()};\n"
        out[
            f"{name}_{w}"
        ] = f"""{header}pub fn run({params}) -> {t if name in PANIC else pair} {{
    {pre}{body}
}}
"""

    arg = f"x: {t}"
    add("plus", arg, "x + (-1)")
    add("minus", arg, "x - (-1)")
    for name, (method, value) in LITERALS.items():
        add(name, arg, f"x.overflowing_{method}({value})", method)
    if w == 8:
        return out
    bias = (1 << (w - 1)) - (1 << (w // 2 - 1)) + 1
    for name, method in zip(WIDE, ("add", "sub"), strict=True):
        add(
            name,
            f"a: {s}",
            f"x.overflowing_{method}({bias})",
            method,
            f"let x: {t} = a.into();\n    ",
        )
    for name, expr in PRODUCTS.items():
        args = "abc" if name == "shared" else "abcd"
        params = ", ".join(f"{a}: {s}" for a in args)
        pre = "".join(
            f"let {b}: {t} = {a}.into();\n    "
            for a, b in zip(args, "xyuv"[: len(args)], strict=True)
        )
        add(name, params, expr, None if name in PANIC else "add", pre)
    return out


def sources():
    return {k: v for w in (8, 16, 32, 64, 128) for k, v in typed_sources(w).items()}
