"""Expose both independently checked prefix results and the residual."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "relationcheck"))
import collect

# Names index base, two signed offsets, left and right. A repeated offset
# suppresses the unused third parameter. The log and selector cases keep
# effects and unequal dataflow observable.
SPREAD = ((0, "+", 1), (0, "+", 2), (3, "-", 4))
COMBINE = ((0, "+", 1), (0, "-", 2), (3, "-", 4))
FAMILIES = {
    "spread": SPREAD,
    "sum": COMBINE,
    "swapped": ((0, "+", 1), (0, "+", 2), (4, "-", 3)),
    "add": ((0, "+", 1), (2, "-", 0), (3, "+", 4)),
    "both": ((1, "-", 0), (2, "-", 0), (3, "-", 4)),
    "double": ((0, "+", 1), (0, "-", 1), (3, "-", 4)),
    "logged": SPREAD,
    "deferred": SPREAD,
    "selected": SPREAD,
    "prices": SPREAD,
    "priceover": COMBINE,
    "wrong": ((0, "+", 1), (0, "+", 2), (3, "+", 4)),
    "wide": SPREAD,
    "reverse": ((0, "-", 1), (0, "-", 2), (3, "-", 4)),
    "opposite": ((0, "-", 1), (0, "+", 2), (3, "-", 4)),
    "fence": SPREAD,
    "different": SPREAD,
    "join": SPREAD,
}
PRODUCTS = ("prices", "priceover")
CONTROL = ("wrong", "wide", "selected", "priceover", "opposite", "different", "join")


def operations(kind, flag):
    if kind == "selected" and not flag:
        return SPREAD[0], (1, "+", 2), SPREAD[2]
    return FAMILIES[kind]


def arguments(kind, width):
    w = width if kind == "wide" else width // 2
    count = 4 if kind in PRODUCTS else 1 if kind == "double" else 2
    return (width,) + (w,) * count + ((width,) if kind == "different" else ())


def program(kind, width):
    t = f"i{width}"
    args = arguments(kind, width)
    ids = "bacde"[: len(args)]
    params = ", ".join(f"{x}: i{k}" for x, k in zip(ids, args, strict=True))
    lines = []
    for x, y in zip(ids[1:], "xyuv"[: len(ids) - 1], strict=True):
        if x == "d" and kind == "different":
            continue
        suffix = "" if kind == "wide" else ".into()"
        lines.append(f"let {y}: {t} = {x}{suffix};")
    names = ["b", "x", "y", "left", "right"]
    if kind in PRODUCTS:
        names[1:3] = ["x * y", "u * v"]
    outputs = names[3:] + ["delta"]
    for i, (a, op, b) in enumerate(FAMILIES[kind]):
        if i == 1 and kind in ("logged", "deferred"):
            lines += ["let mut log = array![];", "log.append(left);"]
            outputs[0] = "*log.at(0)"
            if kind == "logged":
                lines.append("let saved = *log.at(0);")
                outputs[0] = "saved"
        lhs = "d" if kind == "different" and i == 1 else names[a]
        if i == 1 and kind in ("fence", "join"):
            params += ", p: bool"
            if kind == "fence":
                lines.append("if p { panic_with_felt252('blocked'); }")
            else:
                lines.append("let right = if p { b + y } else { y };")
                continue
        if i == 1 and kind == "selected":
            params += ", p: bool"
            lines.append("let other = if p { b } else { x };")
            lhs = "other"
        name = names[i + 3] if i < 2 else "delta"
        lines.append(f"let {name} = {lhs} {op} {names[b]};")
    lines.append("(" + ", ".join(outputs) + ")")
    return (
        f"pub fn run({params}) -> ({t}, {t}, {t}) {{\n    "
        + "\n    ".join(lines)
        + "\n}\n"
    )


def sources():
    return {
        f"{kind}_{w}": program(kind, w) for w in (16, 32, 64, 128) for kind in FAMILIES
    }


OLD = ("endpoint", "44d78803adb3e088af3e6d811e6ba883bb6bc9ab")
NEW = ("residual", "7972960fe563455c13681eb5507aff851079180f")
IMAGE = HERE / "images.json"


def build():
    d = collect.build(OLD, NEW, sources())
    collect.verify(d, OLD, NEW, sources())
    return d


if __name__ == "__main__":
    import json

    data = build()
    with IMAGE.open("x") as out:
        json.dump(data, out, sort_keys=True, indent=0, separators=(",", ":"))
        out.write("\n")
