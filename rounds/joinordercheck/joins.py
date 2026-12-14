"""Independent exact source fixtures and observation functions."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "ordercheck"))
import capture_order
from cases_order import cases as triples

SORT = "let (x,y)=if a<b {(a,b)} else {(b,a)};"
CLIP = "let v=if c<x {x} else if c>y {y} else {c};"
TWO = "let (x,y)=if a<b {(a,b)} else if b<a {(b,a)} else {(a,c)};"
MIXED = "let (x,y)=if a==b {(a,b)} else if b==c {(b,c)} else "
METHODS = {
    "meeting": """let x=if a<b {a} else {b};
            if x<a {return c;} if x!=a {panic_with_felt252('meeting');} b""",
    "meetingrev": """let x=if a>b {a} else {b};
            if x>a {return c;} if a!=x {panic_with_felt252('meetingrev');} b""",
    "sorted": SORT + "if x>y {panic_with_felt252('disorder');} (x,y)",
    "three": """let (x,y)=if a<b {(a,b)} else if a<c {(a,c)} else {(c,a)};
            if x>y {panic_with_felt252('wrong');} (x,y)""",
    "low": """let p=if a<b {a} else {b}; let q=if p<c {p} else {c};
            if q>a || q>b || q>c {panic_with_felt252('minimum');} q""",
    "high": """let p=if a>b {a} else {b}; let q=if p>c {p} else {c};
            if q<a || q<b || q<c {panic_with_felt252('maximum');} q""",
    "clip": "if a>b {panic_with_felt252('limits');} let x=a; let y=b;"
    + CLIP
    + """
            if v<x || v>y {panic_with_felt252('outside');} v""",
    "median": SORT
    + CLIP
    + """if v<x {panic_with_felt252('below');}
            if v>y {panic_with_felt252('above');} v""",
    "axes": """let x=if a<b {a} else {b}; let y=if c>a {c} else {a};
            if x>y {panic_with_felt252('axes');} (x,y)""",
    "identical": MIXED
    + "if a==c {(c,a)} else {return 0;}; if x!=y {panic_with_felt252('alias');} x",
    "distinct": """let (x,y)=if a<b {(a,b)} else if b<a {(b,a)}
            else {if c<=a {return 7;} (a,c)};
            if x==y {panic_with_felt252('false_tie');}
            if x>=y {panic_with_felt252('not_strict');} 8""",
    "unsafe": TWO
    + """if x>y {panic_with_felt252('inverted');}
            if x==y {panic_with_felt252('tied');} (x,y)""",
    "weak": SORT + "if x>=y {panic_with_felt252('same');} x",
    "onebad": """let (x,y)=if a<b {(a,b)} else if a<c {(a,c)} else {(b,c)};
            if x>y {panic_with_felt252('last');} (x,y)""",
    "oneweak": MIXED + "{(a,c)}; if x!=y {panic_with_felt252('unequal');} x",
    "outside": """let x=if a<b {a} else {b}; let y=if c>b {b} else {c};
            if x>y {panic_with_felt252('not_bound');} y""",
    "logged": """let mut log=array![];
            let x=if a<b {log.append(a);a} else {log.append(c);b};
            if x>b {panic_with_felt252('after');} (x,*log.at(0))""",
    "gap": SORT + "y-x",
    "guarded": SORT + "if x>y {panic_with_felt252('inverted');} y-x",
}
PAIR = {"sorted", "three", "axes", "unsafe", "onebad", "logged"}


def sources():
    modules = {}
    for n in (8, 16, 32, 64, 128):
        for t in ("u", "i"):
            ty = t + str(n)
            rows = []
            for key, body in METHODS.items():
                output = f"({ty},{ty})" if key in PAIR else ty
                rows.append(
                    f"pub fn {key}_{ty}(a:{ty},b:{ty},c:{ty})->{output}{{{body}}}"
                )
            modules["checks_" + ty] = "\n".join(rows) + "\n"
    return modules


def expected(key, ty, row):
    a, b, c = row
    lo, hi = sorted((a, b))
    trace = ()
    match key:
        case "meeting":
            value = c if b < a else b
        case "meetingrev":
            value = c if b > a else b
        case "sorted":
            value = lo, hi
        case "three":
            value = (a, b) if a < b else tuple(sorted((a, c)))
        case "low":
            value = min(row)
        case "high":
            value = max(row)
        case "clip":
            value = "limits" if a > b else sorted(row)[1]
        case "median":
            value = sorted(row)[1]
        case "axes":
            value = (lo, max(a, c))
        case "identical":
            value = a if a in (b, c) else b if b == c else 0
        case "distinct":
            value = 8 if a != b or c > a else 7
        case "unsafe":
            value = (
                (lo, hi)
                if a != b
                else "inverted"
                if a > c
                else "tied"
                if a == c
                else (a, c)
            )
        case "weak":
            value = "same" if a == b else lo
        case "onebad":
            value = (
                (a, b) if a < b else (a, c) if a < c else "last" if b > c else (b, c)
            )
        case "oneweak":
            value = a if a == b else b if b == c else c if a == c else "unequal"
        case "outside":
            value = "not_bound" if lo > min(b, c) else min(b, c)
        case "logged":
            event = a if a < b else c
            trace = ((event,),)
            value = lo, event
        case "gap" | "guarded":
            upper = (1 << (int(ty[1:]) - int(ty.startswith("i")))) - 1
            value = hi - lo if hi - lo <= upper else ty + "_sub Overflow"
        case _:
            raise ValueError(key)
    if isinstance(value, str):
        return value, (), trace
    return None, value if isinstance(value, tuple) else (value,), trace


require = capture_order.require
cases = triples
