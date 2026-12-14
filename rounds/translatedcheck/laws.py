"""Independent host oracle and examples of checked comparisons on integer data."""

from __future__ import annotations

import operator
import sys
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from random import Random

HERE = Path(__file__).resolve().parent
sys.path[1:1] = [str(HERE.parent / p) for p in ("userreplay", "joinordercheck")]
from layouts import bounds

COMPARE = {
    "<": operator.lt,
    ">": operator.gt,
    "<=": operator.le,
    ">=": operator.ge,
    "==": operator.eq,
    "!=": operator.ne,
}


def test(predicate, env):
    return COMPARE[predicate[1:-1]](env[predicate[0]], env[predicate[-1]])


@dataclass(frozen=True)
class Case:
    first: str
    second: str
    early: tuple[str, ...]
    late: tuple[str, ...]
    mode: str = "checked"

    def function(self, name, t):
        body = ["let _=(a,b,c,d);"]
        if self.early:
            body.append(
                "if " + " || ".join(self.early) + " {panic_with_felt252('entry');}"
            )
        for v, expr, tag in (("x", self.first, "first"), ("y", self.second, "second")):
            if self.mode == "tagged" or (self.mode == "wrapped" and v == "x"):
                op = "add" if expr[1] == "+" else "sub"
                body.append(f"let ({v},bad)={expr[0]}.overflowing_{op}({expr[2]});")
                if self.mode == "tagged":
                    body.append(f"if bad {{panic_with_felt252('{tag}');}}")
                else:
                    body.append("if !bad {return (x,d);}")
            else:
                body.append(f"let {v}={expr};")
        body.append(
            "if " + " && ".join(self.late) + f" {{panic_with_felt252('{name}');}}"
        )
        body.append("(x,y)")
        return (
            f"pub fn {name}_{t}(a:{t},b:{t},c:{t},d:{t})->({t},{t}){{"
            + "\n".join(body)
            + "}"
        )

    def oracle(self, name, t, args):
        lo, hi = bounds(t)
        env = dict(zip("abcd", args, strict=True))
        if any(test(cond, env) for cond in self.early):
            return "entry"
        for v, expr, tag in (("x", self.first, "first"), ("y", self.second, "second")):
            lhs, rhs = env[expr[0]], env[expr[2]]
            amount = lhs + rhs if expr[1] == "+" else lhs - rhs
            fits = lo <= amount <= hi
            if self.mode == "wrapped" and v == "x":
                if fits:
                    return amount, env["d"]
                amount = lo + (amount - lo) % (hi - lo + 1)
            elif not fits:
                if self.mode == "tagged":
                    return tag
                op = "add" if expr[1] == "+" else "sub"
                suffix = "Underflow" if amount < lo < 0 else "Overflow"
                return f"{t}_{op} {suffix}"
            env[v] = amount
        return (
            name if all(test(cond, env) for cond in self.late) else (env["x"], env["y"])
        )


CASES = {
    "gross": Case("c+a", "c+b", ("a>b",), ("x>y",)),
    "strict": Case("a+c", "c+b", ("a>=b",), ("x>=y",)),
    "refund": Case("c-a", "c-b", ("a<b",), ("x>y",)),
    "balance": Case("a-c", "b-c", ("a>b",), ("x>y",)),
    "fees": Case("a+c", "d+b", ("a>b", "c>d"), ("x>y",)),
    "net": Case("a-c", "b-d", ("a>=b", "c<d"), ("x>=y",)),
    "backadd": Case("a+c", "c+b", (), ("x<y", "a>=b")),
    "backsub": Case("c-a", "c-b", (), ("x>=y", "a>b")),
    "backright": Case("a-c", "b-c", (), ("x==y", "a!=b")),
    "tagged": Case("a+c", "c+b", (), ("x<y", "a>=b"), "tagged"),
    "wrapped": Case("c+a", "c+b", (), ("x<y", "a>=b"), "wrapped"),
    "wrappedsub": Case("c-a", "c-b", (), ("x>=y", "a>b"), "wrapped"),
    "lost": Case("a+c", "b+d", (), ("x<y", "a>=b")),
    "opposite": Case("c+a", "c-b", (), ("x>y", "a<=b")),
    "tie": Case("c+a", "c+b", ("a>b",), ("x>=y",)),
    "separate": Case("c-a", "d-b", (), ("x>=y", "a>b")),
    "cross": Case("a-b", "b-c", (), ("x<y", "a>=c")),
}

TYPES = [s + str(w) for s in ("u", "i") for w in (8, 16, 32, 64, 128)]


def source(t):
    header = "use core::num::traits::{OverflowingAdd,OverflowingSub};"
    return (
        header
        + "\n"
        + "\n".join(case.function(k, t) for k, case in CASES.items())
        + "\n"
    )


def inputs(t):
    lo, hi = bounds(t)
    near = [lo, -1, 0, hi] if lo else [0, 1, hi - 1, hi]
    yield from product(near, repeat=4)
    rng = Random(t + "-checks")
    for _ in range(16):
        yield tuple(rng.randint(lo, hi) for _ in range(4))


def jobs():
    records = []
    for t in TYPES:
        for name, case in CASES.items():
            fn = f"{name}_{t}"
            for i, args in enumerate(inputs(t)):
                value = case.oracle(name, t, args)
                expect = (
                    {"panic": [int.from_bytes(value.encode("ascii"), "big")]}
                    if isinstance(value, str)
                    else {"ok": value}
                )
                records.append(
                    {
                        "id": f"{fn}.{i}",
                        "method": fn,
                        "module": "checks_" + t,
                        "args": list(args),
                        "expect": expect,
                    }
                )
    return records


def schedule(rows):
    spans = []
    minutes = 0
    for base, open_at, close in rows:
        if open_at > close:
            return "offsets"
        start = base + open_at
        finish = base + close
        if finish >= 1 << 64:
            return "u64_add Overflow"
        if spans and spans[-1][1] > start:
            return "overlap"
        spans.append([start, finish])
        minutes += close - open_at
    return [spans, minutes]


def workloads():
    cutoff = (1 << 64) - 1
    cases = {
        "initial": [[cutoff, 1, 0]],
        "first": [[cutoff, 1, 1]],
        "second": [[cutoff, 0, 1]],
        "overlap": [[23, 1, 4], [24, 2, 3]],
        "boundary": [[0, 0, cutoff], [cutoff, 0, 0]],
        "priority": [[0, 0, 11], [0, 1, 3], [cutoff, 1, 1]],
    }
    for n in (0, 1, 8, 32, 128, 256, 512, 1024):
        rows = [[36 * i, i % 9, 9 + i % 12] for i in range(n)]
        cases[str(n)] = rows
        if n:
            cases["late" + str(n)] = rows + [[0, 0, 1]]
    for k, rows in cases.items():
        value = schedule(rows)
        expect = (
            {"panic": [int.from_bytes(value.encode("ascii"), "big")]}
            if isinstance(value, str)
            else {"ok": value}
        )
        yield {
            "id": "roster." + k,
            "module": "schedule",
            "method": "roster",
            "args": [rows],
            "expect": expect,
        }
