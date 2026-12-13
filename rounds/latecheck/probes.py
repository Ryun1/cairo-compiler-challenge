"""Keep one structural difference per call-site variant on the same typed inputs."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "ledgercheck"))
import helpers
from business import Halt
from scenarios import WIDTHS

# isort: split
from corpus import require

KINDS = ("posted", "inside", "denied", "dot", "wide", "large", "twice")
EXPR = "(x*y-u*v, x*u-y*v, x*y-u*v+u*v)"
CALL = "let (m, n, j) = rates::spread(x, y, u, v);"


def replace(text, before, after):
    require(text.count(before) == 1, "source changed")
    return text.replace(before, after)


def make(kind, w):
    raw = helpers.single("mark", w, "default")
    if kind == "posted":
        save = "let mut log = array![]; log.append(b); let b = *log.at(0);"
        return replace(raw, CALL, save + "\n    " + CALL)
    if kind == "inside":
        save = "let mut log = array![]; log.append(x); let x = *log.at(0);"
        return replace(raw, EXPR, save + "\n        " + EXPR)
    if kind == "denied":
        guard = "if y == 0 { panic_with_felt252('denied'); }"
        return replace(raw, EXPR, guard + "\n        " + EXPR)
    if kind == "dot":
        return replace(raw, EXPR, "(x*y+u*v, x*u-y*v, x*y-u*v+u*v)")
    if kind == "wide":
        return replace(raw, f"let x: i{w} = a.into();", f"let x: i{w} = b;")
    if kind == "large":
        raw = replace(raw, EXPR, "(x*y-u*v, x*u-y*v, x*v-y*u, x*x-y*y)")
        raw = replace(raw, "(m, n, j)", "(m, n, j, last)")
        raw = replace(raw, "third, 28", "third, last")
        return replace(raw, f"-> (i{w},i{w},i{w})", f"-> (i{w},i{w},i{w},i{w})")
    if kind == "twice":
        extra = "let (_, second_n, second_j) = rates::spread(v, u, x, y);"
        raw = replace(raw, CALL, CALL + "\n    " + extra)
        raw = replace(raw, "second = n;", "second = if side { second_n } else { n };")
        return replace(raw, "third = j;", "third = if side { second_j } else { j };")
    raise ValueError(kind)


def sources():
    return {f"{kind}_{w}": make(kind, w) for w in WIDTHS for kind in KINDS}


def evaluate(kind, w, row):
    b, x, y, u, v, r, s, t, q, flag = row
    h = 1 << (w - 1)
    logs = ()

    def checked(z, op):
        if not -h <= z < h:
            fault = "Underflow" if z < -h and op != "mul" else "Overflow"
            raise Halt(f"i{w}_{op} {fault}")
        return z

    if kind == "wide":
        x = b
    if kind in ("inside", "posted"):
        logs = ((x if kind == "inside" else b,),)
    try:
        if kind == "denied" and y == 0:
            raise Halt("denied")
        xy = checked(x * y, "mul")
        uv = checked(u * v, "mul")
        m = checked(xy + uv, "add") if kind == "dot" else checked(xy - uv, "sub")
        n = checked(checked(x * u, "mul") - checked(y * v, "mul"), "sub")
        if kind == "large":
            j = checked(x * v - y * u, "sub")
            last = checked(x * x - y * y, "sub")
        else:
            j = checked(checked(xy - uv, "sub") + uv, "add")
            last = 28
        if kind == "twice" and flag:
            n = checked(v * x - u * y, "sub")
            j = v * u
        p = b
        for amount in (r, s, t, q, m):
            p = checked(p + amount, "add")
        return None, (p, n, j, last), logs
    except Halt as error:
        return str(error), (), logs
