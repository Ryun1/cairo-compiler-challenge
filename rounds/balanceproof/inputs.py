"""Use the original balance workloads and targeted sharing controls."""

import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(1, str(HERE.parent / "balanceplan"))
import fixtures


def render(xs):
    return "[" + ",".join(map(str, xs)) + "]"


@dataclass(frozen=True)
class Case:
    name: str
    code: str
    debit: bool
    # Natural multiplicities of charges (debit) or all addends (credit).
    weights: tuple[int, ...]
    lean: str
    post: bool = False


def arg(i):
    return f"(.arg {i})"


def plus(a, b):
    return f"(.plus {a} {b})"


def twice(a, n=1):
    for _ in range(n):
        a = f"(.twice {a})"
    return a


def chain(name, code, debit, n, indices):
    if debit:
        lean = ".debit " + render(indices)
    else:
        expr = arg(0)
        for i in indices:
            expr = plus(expr, arg(i))
        lean = ".credit " + expr
    return Case(
        name,
        code,
        debit,
        tuple(indices.count(i) + (i == 0 and not debit) for i in range(n)),
        lean,
    )


def other():
    for name, debit, n, items in (
        ("opening_first", True, 2, [0, 1] * 9),
        ("opening_late", True, 2, [1] * 13 + [0] + [1] * 7),
        ("alias_all", True, 1, [0] * 15),
        ("alias_credit", False, 2, [0, 0, 1] * 8),
        ("zigzag", True, 4, [3, 2, 1, 2, 1, 1] * 4),
    ):
        args = ",".join(f"v{i}:u128" for i in range(n))
        sign = "-" if debit else "+"
        body = "v0" + "".join(sign + f"v{i}" for i in items)
        yield chain(name, f"pub fn {name}({args})->u128 {{ {body} }}", debit, n, items)
    for name, n, mixed in (
        ("shared", 6, True),
        ("wide", 121, True),
        ("full", 122, False),
    ):
        args = "x:u128, y:u128" if mixed else "x:u128"
        fields = "x+y" if mixed else "x"
        code = f"pub fn {name}({args})->u128 {{ let a0={fields};\n"
        code += "\n".join(f"let a{j + 1}=a{j}+a{j};" for j in range(n)) + f"\na{n} }}"
        expr = plus(arg(0), arg(1)) if mixed else arg(0)
        yield Case(
            name, code, False, (1 << n,) * (1 + mixed), ".credit " + twice(expr, n)
        )
    # Demand flows through two distinct consumers of the same producer.
    code = """pub fn fork(a:u128,b:u128,c:u128)->u128 {
    let p=a+b;
    let q=p+p;
    let r=p+c;
    let s=q+r;
    let t=s+s;
    let u=t+t;
    let v=u+q;
    v+v
}"""
    p = plus(arg(0), arg(1))
    q = twice(p)
    r = plus(p, arg(2))
    expr = twice(plus(twice(plus(q, r), 2), q))
    yield Case("fork", code, False, (28, 28, 8), ".credit " + expr)


def cases():
    for name, code, sign, n, width in fixtures.methods():
        if sign == "*":
            yield Case(
                name,
                code,
                False,
                (1 << n,),
                ".credit " + twice(arg(0), min(n, 122)),
                n == 123,
            )
            continue
        items = [j % width + 1 for j in range(n)]
        yield chain(name, code, sign == "-", width + 1, items)
    yield from other()


def sources():
    blocks = fixtures.program().split("#[inline(never)]\n")
    cases_by_name = {item.name: item for item in cases()}
    out = {k: "#[inline(never)]\n" + v.code + "\n" for k, v in cases_by_name.items()}
    for block in blocks[1:]:
        name = block.split("(")[0].split()[-1]
        code = "#[inline(never)]\n" + block
        if name in out and code.strip() != out[name].strip():
            raise ValueError("fixture source drift")
        out[name] = code
    return out
