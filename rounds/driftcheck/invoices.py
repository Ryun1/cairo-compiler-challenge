"""Minimal signed credit and debit callers with typed spines and negative controls."""

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "relationcheck"))
import collect

OLD = ("residual", "7972960fe563455c13681eb5507aff851079180f")
NEW = ("drift", "88ba4bae302c6f5959ef8fd9b51d6be2df464e62")
IMAGE = HERE / "images.json"
SPINES = ("credit", "debit")
MIXED = {
    "commute": "y + (x + b)",
    "reuse": "b + x + y + x",
    "shared": "let part = x + y; (b + part) + part",
    "mixed": "b + x - y",
    "signed": "b + x + y",
    "repeat": "let p = b + x; p + p",
    "live": "let p = b + x; (p, p + y)",
    "pause": "let p = b + x; if p == 0 { panic_with_felt252('pause'); } p + y",
    "wrap": "let (p, f) = b.overflowing_add(x); if f { return (p, f); } p.overflowing_add(y)",
}
CONTROL = ("mixed", "signed", "repeat", "live", "pause", "wrap")


def caller(kind, w, n):
    t = f"i{w}"
    term = f"{'i' if kind == 'signed' else 'u'}{w // 2}"
    names = list("xy")[:n] if kind not in SPINES else [f"x{i}" for i in range(n)]
    params = [f"b: {t}"] + [f"a{i}: {term}" for i in range(n)]
    pre = [f"let {x}: {t} = a{i}.into();" for i, x in enumerate(names)]
    if kind in SPINES:
        expr = (" + " if kind == "credit" else " - ").join(["b", *names])
    else:
        expr = MIXED[kind]
    header = "use core::num::traits::OverflowingAdd;\n" if kind == "wrap" else ""
    ret = {"live": f"({t}, {t})", "wrap": f"({t}, bool)"}.get(kind, t)
    return (
        header
        + f"pub fn run({', '.join(params)}) -> {ret} {{\n    "
        + "\n    ".join([*pre, expr])
        + "\n}\n"
    )


def sources():
    all_cases = {}
    for w in (16, 32, 64, 128):
        for kind in SPINES:
            lengths = (2, 3, 4, 8, 16, 32) if w in (16, 128) else (2, 3, 4, 8)
            for n in lengths:
                all_cases[f"{kind}_{w}_{n}"] = caller(kind, w, n)
        for kind in MIXED:
            n = 1 if kind == "repeat" else 2
            all_cases[f"{kind}_{w}_{n}"] = caller(kind, w, n)
    return all_cases


def build():
    d = collect.build(OLD, NEW, sources())
    collect.verify(d, OLD, NEW, sources())
    return d


if __name__ == "__main__":
    data = build()
    with IMAGE.open("x") as f:
        json.dump(data, f, sort_keys=True, indent=0, separators=(",", ":"))
        f.write("\n")
