"""Bind the called default spread to four signed factors and three exact outputs."""

import gzip
import json

from helpers import DEALS, OUTPUT, Call, Root, confirm, encode, expected, samples
from scenarios import HERE, WIDTHS

# isort: split
from corpus import require
from proofs import check_lines
from routing import declarations, result

FILES = (
    "signed/Signed.lean",
    "signedmul/Product.lean",
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "relationcheck/Paths.lean",
    "linearmulcheck/Products.lean",
    "ledgercheck/Spread.lean",
)


def check(d):
    confirm(d)
    lines = [(HERE.parent / file).read_text() for file in FILES]
    names = {
        "Spread.arithmetic",
        "Monomial.exactAdd",
        "Monomial.exactSub",
        "Monomial.exactProduct",
    }

    def prove(name, goal):
        lines.extend(
            (f"theorem {name} : {goal} := by decide +kernel", f"#print axioms {name}")
        )
        names.add(name)

    for w in WIDTHS:
        h = 1 << (w - 1)
        n = 1 << (w // 2 - 1)
        prove(
            f"width_{w}",
            f"2≤({n}:Int) ∧ ({h}:Int)=2*({n}*{n}) ∧ 2*({h}:Int)≤Checked.Signed.W",
        )
        for kind, deal in DEALS.items():
            key = f"{kind}_{w}_default"
            p = d["images"][key]
            root = Root(p)
            for pc in range(4):
                i = root.code[pc]
                require(
                    (i.flags, i.dst, i.lhs, i.rhs) == (18442, 0, -1, pc - 11),
                    "argument order",
                )
            call = root.code[4]
            require(call.flags == 4356, "missing helper call")
            idx = [e[2] for e in p["entries"]].index(4 + call.imm)
            spec = list(declarations(p["sierra"], p["entries"]))[idx]
            require(spec[:2] == ([f"i{w // 2}"] * 4, result(w, 3)), "wrong helper ABI")
            begin, end = [p["entries"][j][2] for j in (idx, idx + 1)]
            require(not any(begin <= i < end for i in root.hints), "unexpected witness")
            body = p["words"][begin:end]
            prove(f"bound_{key}", f"Spread.correct {body}")
            # First product now x*u instead of x*y.
            ins = root.code[begin]
            require(
                (ins.flags, ins.lhs, ins.rhs) == (18506, -6, -5), "unexpected product"
            )
            wrong = p["words"].copy()
            wrong[begin] += 1 << 32
            prove(f"altered_{key}", f"¬ Spread.correct {wrong[begin:end]}")
            mutant = Root(dict(p, words=wrong))
            row = next(samples(w))
            oracle = encode(expected(deal, w, row))
            require(
                Call(root, row).run() == oracle and Call(mutant, row).run() != oracle,
                "unchallenged product",
            )
    check_lines("\n".join(lines) + "\n", names)
    print("8 specialized spread checks and 8 rejected coefficient changes")


if __name__ == "__main__":
    check(json.loads(gzip.decompress(OUTPUT.read_bytes())))
