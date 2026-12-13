"""Symbolically check the entire inlined transaction and all reached panic constructors."""

from dataclasses import dataclass

from snapshot_late import HERE, OUTPUT, read, require, validate

# isort: split
from execute import Root
from plan import W, label
from proofs import check_lines
from scenarios import WIDTHS
from trace_lean import array

FILES = (
    "signed/Signed.lean",
    "signedmul/Product.lean",
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "relationcheck/Paths.lean",
    "linearmulcheck/Products.lean",
    "ledgercheck/Spread.lean",
    "drift/Drift.lean",
    "driftcheck/Receipts.lean",
    "driftcheck/Linear.lean",
    "latecheck/Book.lean",
)


@dataclass(frozen=True)
class Term:
    terms: tuple
    expression: str

    def __add__(self, other):
        return Term(
            tuple(x + y for x, y in zip(self.terms, other.terms, strict=True)),
            f"({self.expression}+{other.expression})",
        )

    def __sub__(self, other):
        return Term(
            tuple(x - y for x, y in zip(self.terms, other.terms, strict=True)),
            f"({self.expression}-{other.expression})",
        )

    def code(self, bias=0):
        return f"⟨⟨{list(self.terms)},{bias}⟩⟩"


B, R, S, T, Q, XY, XU, YV, UV = [
    Term(tuple(int(i == j) for j in range(9)), expr)
    for i, expr in enumerate(("b", "r", "s", "t", "q", "x*y", "x*u", "y*v", "u*v"))
]


def expressions(kind, side):
    m, n = XY - UV, XU - YV
    if kind == "mark":
        p = B + R + S + T + Q
        return [("+", p), ("+", p + m)], (p + m, n, XY), 28
    left = B + (m if side else n)
    right = B + XY
    diff = left - right
    next_right = right + S + T
    return (
        [("+", left), ("+", right), ("-", diff), ("+", next_right)],
        (diff, left, next_right),
        34,
    )


def obligations(image, w, kind):
    r = Root(image)
    require(r.has_rc and r.tagged, "wrong signature")
    reachable = set()
    todo = [0]
    while todo:
        pc = todo.pop()
        if pc in reachable:
            continue
        reachable.add(pc)
        inst = r.code[pc]
        if inst.flags in (4356, 263, 518, 519, 2566):
            todo.append(pc + inst.imm)
        if inst.flags not in (263, 8331):
            todo.append(pc + inst.length)
    sites = sorted(pc for pc in reachable if r.code[pc].flags == 2566)
    require(len(sites) == (4 if kind == "mark" else 8), "wrong guard count")
    actual = {pc: h for pc, h in r.hints.items() if pc in reachable}
    (payload,) = [pc for pc, h in actual.items() if h[0] == "AllocSegment"]
    dst = ("cell", "AP", 0)
    h = 1 << (w - 1)
    expected = {payload: ("AllocSegment", dst)}
    for ok, high in zip(sites[::2], sites[1::2], strict=True):
        require(high == ok + 2, "wrong selector")
        expected[ok] = (
            "TestLessThan",
            ("sum", ("read", ("cell", "AP", -1)), ("imm", h)),
            ("imm", 2 * h),
            dst,
        )
        expected[high] = ("TestLessThan", ("read", ("cell", "AP", -2)), ("imm", W), dst)
    require(actual == expected, "reached hint mismatch")
    return sites, payload


def path(w, kind, sites, side, stop, high):
    h = 1 << (w - 1)
    tests, values, seal = expressions(kind, side)
    bits = []
    probes = []
    checks = []
    error = "none"
    for j, (op, x) in enumerate(tests):
        probes.append(f"({sites[2 * j]},false,{x.code()})")
        if stop == j:
            bits += ["false", str(high).lower()]
            probes.append(f"({sites[2 * j + 1]},true,{x.code()})")
            checks.append("lin " + x.code(-h if high else W + h))
            frame = ["num 1", "num 0", "num 0", "msg 0", "msg 1"]
            error = f'some (num (label "{label(w, op, high)}"))'
            break
        bits.append("true")
        checks.append("lin " + x.code(h))
        if w < 128:
            checks.append("lin " + x.code(W - h))
    else:
        frame = ["num 0", *("lin " + x.code() for x in values), f"num {seal}"]
    frame.insert(0, f"rc {len(checks)}")
    fp = [
        f"num {side}",
        *("lin " + x.code() for x in (Q, T, S, R)),
        "factor 3",
        "factor 2",
        "factor 1",
        "factor 0",
        "lin " + B.code(),
        "rc 0",
    ]
    state = f"({{fp:={array(fp)},bits:={array(bits)}}} : State Book)"
    expected = f"some ⟨{array(frame)},{array(checks)},{array(probes)},none,{error}⟩"
    return state, expected


def proof(images, w):
    lines = [(HERE.parent / p).read_text() for p in FILES] + [
        "open Checked.Signed Resolve Resolve.Cell Ledger",
        "set_option maxRecDepth 16384",
        "set_option maxHeartbeats 6000000",
    ]
    names = {
        "Ledger.sequence",
        "Ledger.arithmetic",
        "Ledger.product",
        "Spread.arithmetic",
        "Invoice.agreement",
        "Resolve.branch",
        "Checked.Signed.flags",
    }

    def add(name, body):
        lines.extend([f"theorem {name} {body}", f"#print axioms {name}"])
        names.add(name)

    h = 1 << (w - 1)
    n = 1 << (w // 2 - 1)
    add(
        f"capacity_{w}",
        f": 2≤({n}:Int) ∧ ({h}:Int)=2*({n}*{n}) ∧ 2*({h}:Int)≤W ∧ 4*(2*({n}:Int)-1)<{h} := by decide +kernel",
    )
    total = 0
    for kind in ("mark", "net"):
        key = f"{kind}_{w}_default"
        p = images[key]
        sites, payload = obligations(p, w, kind)
        words = p["words"]
        lines.append(f"def code_{key} : Words := {words}")
        for side in (0, 1):
            tests, values, _ = expressions(kind, side)
            claims = [
                f"Ledger.eval {t.code()} b r s t q x y u v = {t.expression}"
                for t in [*(x for _, x in tests), *values]
            ]
            add(
                f"forms_{key}_{side}",
                "(b r s t q x y u v : Int) : "
                + " ∧ ".join(claims)
                + " := by\n  simp [Ledger.eval,Ledger.columns,Invoice.value,Invoice.dot] <;> omega",
            )
            for j in range(1 + 2 * len(tests)):
                state, want = path(w, kind, sites, side, j // 2, bool(j % 2))
                expr = f"run code_{key} 6 {len(words)} {payload} 120 0 {state}"
                add(f"path_{key}_{side}_{j}", f": {expr}={want} := by decide +kernel")
                total += 1
    check_lines("\n".join(lines) + "\n", names)
    require(total == 28, "missing branch")
    print(w, "symbolic paths", total, flush=True)


if __name__ == "__main__":
    d = read(OUTPUT)
    validate(d)
    for w in WIDTHS:
        proof(d["programs"]["B"], w)
