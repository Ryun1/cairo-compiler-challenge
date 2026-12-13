"""Ordered arithmetic, repeated operands, branch siblings and dead-but-fallible expressions."""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "latecheck"))
import snapshot_late as capture

# isort: split
from business import Halt
from scenarios import WIDTHS

PATTERNS = {
    "repeat": "(x*y, x*y, x*y, x*y)",
    "ordered": "(x-y, y-x, x+y, x*y)",
    "swapped": "(x*y, y*x, x*y, y*x)",
    "common": "(x*y, u*v, x*y-u*v, x*y-u*v)",
    "rebind": "let p=x*y; let x=u; let q=x*y; (p,q,x*y,q)",
    "alias": "let p=x*y; let view=@p; (*view,p,x*y,p)",
    "nested": "let m=x*y-u*v; let n=x*y-u*v; (m,n,m+u*v,n+u*v)",
    "fork": "let p=if side { x*y } else { y*u }; (p,x*y,y*u,p)",
    "sibling": "if side { (x*y,x*y,u*v,x+y) } else { (u*v,x*y,u*v,y-x) }",
    "joined": "let p=if side { x*y } else { v*u }; let q=if side { x*y } else { u*x }; (p,q,x*y,y*x)",
    "halt": "let p=x*y; if side { panic_with_felt252('halt'); } (p,x*y,p,x*y)",
    "write": "let p=x*y; let mut log=array![]; log.append(p); let price=*log.at(0); if side { panic_with_felt252('booked'); } (price,p,x*y,x*y)",
    "dead": "let _=x*y; let _=x+y; let _=x-y; (u,v,x,y)",
    "unsafe": "let _=b+x; let _=y*y; let _=b+u; (x,y,u,v)",
    "corner": "let _=x*y+u*v; (x,y,u,v)",
    "pressure": "let m=x*y; let n=u*v; let p=b+m; let q=b+n; (p,q,x*y,u*v)",
}


def caller(kind, w):
    body = PATTERNS[kind]
    t = f"i{w}"
    args = [f"b: {t}", *[f"{c}: i{w // 2}" for c in ("a", "c", "d", "e")], "side: bool"]
    used = set(re.findall(r"\b[xyuv]\b", body))
    bindings = [
        f"let {x}: {t} = {raw}.into();"
        for x, raw in zip("xyuv", "acde", strict=True)
        if x in used
    ]
    return (
        f"pub fn apply({', '.join(args)}) -> ({', '.join([t] * 4)}) {{\n    "
        + "\n    ".join([*bindings, body])
        + "\n}\n"
    )


def sources():
    return {f"{kind}_{w}": caller(kind, w) for w in WIDTHS for kind in PATTERNS}


def inputs():
    return sources() | capture.program_set() | capture.helpers.targets()


def outcomes(kind, w, row):
    b, x, y, u, v, side = row
    h = 1 << (w - 1)
    m = x * y
    n = u * v
    logs = ()

    def add(left, right):
        value = left + right
        if value >= h:
            raise Halt(f"i{w}_add Overflow")
        if value < -h:
            raise Halt(f"i{w}_add Underflow")
        return value

    try:
        if kind == "write":
            logs = ((m,),)
            if side:
                raise Halt("booked")
        if kind == "halt" and side:
            raise Halt("halt")
        if kind == "unsafe":
            add(b, x)
            add(b, u)
        if kind == "corner":
            add(m, n)
        if kind == "pressure":
            return None, (add(b, m), add(b, n), m, n), logs
        choice = m if side else y * u
        table = {
            "repeat": (m,) * 4,
            "ordered": (x - y, y - x, x + y, m),
            "swapped": (m,) * 4,
            "common": (m, n, m - n, m - n),
            "rebind": (m, u * y, u * y, u * y),
            "alias": (m,) * 4,
            "nested": (m - n, m - n, m, m),
            "fork": (choice, m, y * u, choice),
            "sibling": (m, m, n, x + y) if side else (n, m, n, y - x),
            "joined": (m, m, m, m) if side else (n, u * x, m, m),
            "halt": (m,) * 4,
            "write": (m,) * 4,
            "dead": (u, v, x, y),
            "unsafe": (x, y, u, v),
            "corner": (x, y, u, v),
        }
        return None, table[kind], logs
    except Halt as error:
        return str(error), (), logs
