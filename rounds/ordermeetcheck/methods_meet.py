"""Signed and unsigned three-variable order selection tests, with a reference oracle."""

import sys
from contextlib import contextmanager
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[1:1] = [str(HERE.parent / name) for name in ("joinordercheck", "userreplay")]
import joins
import replay_order as replay
from layouts import bounds

LOW = "let x=if a<b {a} else {b};"
HIGH = "let x=if a>b {a} else {b};"
SORT = "let (x,y)=if a<b {(a,b)} else {(b,a)};"
# Include both previously observed misses as literal source copies.
METHODS = {
    "meeting": joins.METHODS["meeting"],
    "meetingrev": joins.METHODS["meetingrev"],
    "nestedlow": LOW
    + """let z=if x<c {x} else {c};
        if z<a {return c;} if a!=z {panic_with_felt252('lower');} b""",
    "nestedhigh": HIGH
    + """let z=if x>c {x} else {c};
        if z>a {return c;} if z!=a {panic_with_felt252('upper');} b""",
    "priority": "if c<a {panic_with_felt252('auth');}"
    + LOW
    + """
        if x<a {panic_with_felt252('limit');}
        if x!=a {panic_with_felt252('impossible');}
        if c==x {panic_with_felt252('plateau');} b""",
    "pairlow": SORT
    + """if x<a {return (c,y);}
        if x!=a {panic_with_felt252('wrong');}
        if x==y {panic_with_felt252('equal');} (x,y)""",
    "pairhigh": SORT
    + """if y>a {return (x,c);}
        if a!=y {panic_with_felt252('wrong');}
        if x==y {panic_with_felt252('equal');} (y,x)""",
    "reverseweak": LOW
    + """if x<b {return a;}
        if x==b {c} else {panic_with_felt252('not_b');}""",
    "joint": LOW
    + """if x<c {return c;} if c<a {return b;}
        if x!=a {panic_with_felt252('chain');} a""",
    "reversed": HIGH
    + """if x>c {return c;} if c>a {return b;}
        if a!=x {panic_with_felt252('chain');} a""",
    "weaklow": LOW
    + """if x<a {panic_with_felt252('before');}
        if b==x {panic_with_felt252('tie');} c""",
    "weakhigh": HIGH
    + """if x>a {panic_with_felt252('before');}
        if x==b {panic_with_felt252('tie');} c""",
    "lostlow": """let x=if a<b {a} else if a>c {b} else {c};
        if x<a {panic_with_felt252('before');}
        if x!=a {panic_with_felt252('after');} b""",
    "losthigh": """let x=if a>b {a} else if a<c {b} else {c};
        if x>a {panic_with_felt252('before');}
        if a!=x {panic_with_felt252('after');} b""",
    "unrelated": HIGH
    + """if x>c {panic_with_felt252('outside');}
        if x!=a {panic_with_felt252('different');} b""",
    "limit": LOW
    + """if x<c {panic_with_felt252('outside');}
        if a!=x {panic_with_felt252('different');} b""",
}
PAIR = {"pairlow", "pairhigh"}


def sources():
    modules = {}
    for width in (8, 16, 32, 64, 128):
        for sign in ("u", "i"):
            ty = sign + str(width)
            rows = []
            for name, body in METHODS.items():
                out = f"({ty},{ty})" if name in PAIR else ty
                rows.append(
                    f"pub fn {name}_{ty}(a:{ty},b:{ty},c:{ty})->{out}{{{body}}}"
                )
            modules["checks_" + ty] = "\n".join(rows) + "\n"
    return modules


def answer(name, a, b, c):
    match name:
        case "meeting":
            return b if a <= b else c
        case "meetingrev":
            return b if a >= b else c
        case "nestedlow":
            return b if min(a, b, c) == a else c
        case "nestedhigh":
            return b if max(a, b, c) == a else c
        case "priority":
            return "auth" if c < a else "limit" if b < a else "plateau" if a == c else b
        case "pairlow":
            return (c, a) if b < a else "equal" if a == b else (a, b)
        case "pairhigh":
            return (a, c) if b > a else "equal" if a == b else (a, b)
        case "reverseweak":
            return a if a < b else c
        case "joint":
            return c if c > min(a, b) else b if c < a else a
        case "reversed":
            return c if c < max(a, b) else b if c > a else a
        case "weaklow":
            return "before" if b < a else "tie" if a == b else c
        case "weakhigh":
            return "before" if b > a else "tie" if a == b else c
        case "lostlow":
            if a >= b and a < c:
                return "after"
            return "before" if a > b and a > c else b
        case "losthigh":
            if a <= b and a > c:
                return "after"
            return "before" if a < b and a < c else b
        case "unrelated":
            return "outside" if max(a, b) > c else "different" if b > a else b
        case "limit":
            return "outside" if min(a, b) < c else "different" if b < a else b
        case _:
            raise ValueError(name)


def expected(name, _ty, row):
    value = answer(name, *row)
    if isinstance(value, str):
        return value, (), ()
    return None, value if isinstance(value, tuple) else (value,), ()


@contextmanager
def bind():
    old = replay.methods, replay.PAIR, replay.expected
    try:
        replay.methods = lambda _: METHODS
        replay.PAIR = PAIR
        replay.expected = expected
        yield
    finally:
        replay.methods, replay.PAIR, replay.expected = old


def jobs():
    out = []
    for module in sources():
        ty = module.split("_")[1]
        lo, hi = bounds(ty)
        values = (lo, 0 if lo < 0 else 1, hi)
        for name in METHODS:
            method = name + "_" + ty
            for i, args in enumerate(product(values, repeat=3)):
                value = answer(name, *args)
                expect = (
                    {"panic": [int.from_bytes(value.encode("ascii"), "big")]}
                    if isinstance(value, str)
                    else {"ok": value}
                )
                out.append(
                    {
                        "module": module,
                        "method": method,
                        "id": f"{method}.{i}",
                        "args": list(args),
                        "expect": expect,
                    }
                )
    return out
