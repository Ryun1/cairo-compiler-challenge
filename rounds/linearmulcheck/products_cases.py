"""Bounded products and cancellation controls independent of compiler output."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "relationcheck"))
import collect

EXPRS = {
    "same": "x*y-u*v+u*v",
    "swapped": "x*y-u*v+v*u",
    "outer": "v*u+(y*x-u*v)",
    "repeat": "x*y-u*u+u*u",
    "reversed": "u*v-(u*v-x*y)",
    "wrong": "x*y-u*v+u*y",
    "prefix": "x*y+u*v-u*v",
    "sibling": "x*y-u*v+x*y",
    "difference": "x*y-u*v-y*x",
    "branch": "(if p {x*y-u*v} else {x*v})+v*u",
    "logged": "net+v*u",
    "wide": "net+v*u",
}


def sources():
    cases = {k: v for k, v in collect.sources().items() if k.startswith("half_")}
    for k in (16, 32, 64, 128):
        t = f"i{k}"
        for kind, expr in EXPRS.items():
            ty = t if kind == "wide" else f"i{k // 2}"
            args = ", ".join(f"{name}: {ty}" for name in "abcd")
            if kind == "branch":
                args += ", p: bool"
            pre = "\n    ".join(
                f"let {x}: {t} = {a}" + (";" if kind == "wide" else ".into();")
                for x, a in zip("xyuv", "abcd", strict=True)
            )
            if kind in ("logged", "wide"):
                pre += "\n    let net = x*y-u*v;"
            out = f"({t}, {t})"
            value = "(ans, x*u+y*v)"
            if kind == "logged":
                pre += "\n    let mut log=array![]; log.append(net);"
                value = "(ans, *log.at(0))"
            elif kind == "wide":
                value = "(ans, net)"
            cases[f"{kind}_{k}"] = f"""pub fn run({args}) -> {out} {{
    {pre}
    let ans = {expr};
    {value}
}}
"""
    return cases
