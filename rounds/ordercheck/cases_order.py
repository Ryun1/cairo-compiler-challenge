"""Comparison chains and adverse joins with distinct success and failure observations."""

from itertools import product
from random import Random

COMMON = {
    "window": """if a>=b {panic_with_felt252('open');}
              if b>c {panic_with_felt252('close');}
              if a>=c {panic_with_felt252('cross');}
              4""",
    "weak": """if a>b {return 1;} if b>c {return 2;}
             if c<a {3} else if c==a {4} else {5}""",
    "strict": """if a>b {return 1;} if b>=c {return 2;}
               if a==c {3} else {4}""",
    "reverse": """if a<b {return 1;} if b<c {return 2;}
                if a<c {3} else {4}""",
    "ties": """if a<b {return 1;} if a>b {return 2;}
             if b!=a {panic_with_felt252('tie');} c""",
    "alias": """if a!=b {return 1;} if b>=c {return 2;}
              if c<=a {3} else {4}""",
    "alias2": """if b!=a {return 1;} if c!=b {return 2;}
               if a!=c {3} else {4}""",
    "parallel": """if a<b {if b<=c {return 1;} } else if b>c {return 2;}
                 if c<=a {3} else {4}""",
    "choose": """let p=if a<b {a} else {c}; if p>b {return 1;}
               if b<c {return 2;} if a<=b {3} else {4}""",
    "other": """let p=if a<=b {1} else {2}; if b<c {return p;}
              if a<=c {5} else {6}""",
    "danger": """if a<b {if b<c {return 1;}}
               if a==c {panic_with_felt252('equal');}
               if a>c {2} else {3}""",
    "post": """let log=array![a];
             if a>=b {panic_with_felt252('logged');}
             if b>c {panic_with_felt252('denied');}
             if c<=a {panic_with_felt252('impossible');}
             return *log.at(0);""",
    "same": """let view=@a;let alias=*view;
             if alias!=a {panic_with_felt252('alias');}
             if a<b {b} else {c}""",
    "fork": """if a>=b {if b<c {return 1;} if a<c {2} else {3}}
             else {if c<=b {return 4;} if c<=a {5} else {6}}""",
    "weakonly": """if a>b {return 1;} if b>c {return 2;}
                 if a==c {panic_with_felt252('not_strict');} 4""",
}
UNSIGNED = {
    "difference": """if a>b {return c;} if b>c {return b;} c-a""",
    "held": """if a>=b {return (a,1);} if b>c {return (b,2);}
             let (d,bad)=a.overflowing_sub(c); if bad {(d,3)} else {(d,4)}""",
    "plus": """let (d,bad)=a.overflowing_add(b);
             if bad {if d>=a {panic_with_felt252('sum_a');}
                     if d>=b {panic_with_felt252('sum_b');} (d,1)}
             else {if d<a {panic_with_felt252('low_a');}
                   if d<b {panic_with_felt252('low_b');} (d,2)}""",
    "minus": """let (d,bad)=a.overflowing_sub(b);
              if bad {if a>=d {panic_with_felt252('borrow');} (d,1)}
              else {if d>a {panic_with_felt252('debit');} (d,2)}""",
    "carry": """let (d,bad)=a.overflowing_add(b);
              if bad {if a>c {return 1;} if d>=c {2} else {3}}
              else {if a<c {return 4;} if d<c {5} else {6}}""",
    "borrow": """let (d,bad)=a.overflowing_sub(b);
               if bad {if a<c {return 1;} if d<=c {2} else {3}}
               else {if a>c {return 4;} if d>c {5} else {6}}""",
}
PAIR = {"plus", "minus", "held"}


def methods(ty):
    return COMMON if ty.startswith("i") else COMMON | UNSIGNED


def source(ty):
    lines = (
        ["use core::num::traits::{OverflowingAdd,OverflowingSub};"]
        if ty.startswith("u")
        else []
    )
    for key, body in methods(ty).items():
        output = f"({ty},{ty})" if key in PAIR else ty
        lines.append(f"pub fn {key}_{ty}(a:{ty},b:{ty},c:{ty})->{output}{{{body}}}")
    return "\n".join(lines) + "\n"


def sources():
    return {
        "checks_" + s + str(w): source(s + str(w))
        for w in (8, 16, 32, 64, 128)
        for s in ("i", "u")
    }


def cases(ty):
    m = 1 << int(ty[1:])
    lo = -(m // 2) if ty[0] == "i" else 0
    hi = lo + m - 1
    near = {lo, lo + 1, lo + 2, hi - 2, hi - 1, hi, 0, 1, -1 if lo else hi // 2}
    yield from product(sorted(near), repeat=3)
    rng = Random(ty)
    for _ in range(65):
        yield tuple(rng.randint(lo, hi) for _ in range(3))


def expected(key, ty, row):
    a, b, c = row
    modulus = 1 << int(ty[1:])
    log = ((a,),) if key == "post" else ()

    def outcome():
        if key in ("window", "post"):
            if a >= b:
                return "logged" if log else "open"
            if b > c:
                return "denied" if log else "close"
            return a if log else 4
        if key == "weak":
            return 1 if a > b else 2 if b > c else 4 if c == a else 5
        if key == "strict":
            return 1 if a > b else 2 if b >= c else 4
        if key == "reverse":
            return 1 if a < b else 2 if b < c else 4
        if key == "ties":
            return 1 if a < b else 2 if a > b else c
        if key == "alias":
            return 1 if a != b else 2 if b >= c else 4
        if key == "alias2":
            return 1 if b != a else 2 if c != b else 4
        if key == "parallel":
            return 1 if a < b <= c else 2 if c < b <= a else 3 if c <= a else 4
        if key == "choose":
            p = a if a < b else c
            return 1 if p > b else 2 if b < c else 3 if a <= b else 4
        if key == "other":
            return (1 if a <= b else 2) if b < c else 5 if a <= c else 6
        if key == "danger":
            return 1 if a < b < c else "equal" if a == c else 2 if a > c else 3
        if key == "same":
            return b if a < b else c
        if key == "fork":
            return (1 if b < c else 3) if a >= b else 4 if c <= b else 6
        if key == "weakonly":
            return 1 if a > b else 2 if b > c else "not_strict" if a == c else 4
        if key == "difference":
            return c if a > b else b if b > c else c - a
        if key == "held":
            return (a, 1) if a >= b else (b, 2) if b > c else ((a - c) % modulus, 3)
        if key == "plus":
            return ((a + b) % modulus, 1 if a + b >= modulus else 2)
        if key == "minus":
            return ((a - b) % modulus, 1 if a < b else 2)
        if key == "carry":
            return (1 if a > c else 3) if a + b >= modulus else 4 if a < c else 6
        if key == "borrow":
            return (1 if a < c else 3) if a < b else 4 if a > c else 6
        raise ValueError(key)

    value = outcome()
    # Both released compilers delay this local array until the return.
    # Failure has a payload and no other allocated segment.
    if isinstance(value, str):
        return value, (), ()
    return None, (value if isinstance(value, tuple) else (value,)), log
