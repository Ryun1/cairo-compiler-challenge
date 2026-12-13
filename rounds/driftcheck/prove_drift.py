"""Bind assembled arithmetic to exact coefficients, PCs, hints and return frames."""

from invoices import HERE

# isort: split
from plan import W, label
from proofs import check_lines
from trace_lean import array

FILES = (
    "signed/Signed.lean",
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "relationcheck/Paths.lean",
    "drift/Drift.lean",
    "driftcheck/Receipts.lean",
    "driftcheck/Linear.lean",
    "driftcheck/Spine.lean",
)


def coeff(f, j):
    # The first coordinate represents the unrestricted balance.
    if f.spine:
        return [1] + [(-1 if f.debit else 1) if i <= j else 0 for i in range(f.n)]
    if f.kind == "repeat":
        return [j + 1, j + 1]
    if f.kind == "shared":
        return [1, j + 1, j + 1]
    if f.kind == "mixed":
        return [1, 1, -j]
    return [1, 1 + int(j == 2), int(j >= 1)]


def form(c, k=0):
    return f"⟨{c},{k}⟩"


def receipt(f, passed, high, pause):
    h = f.h
    bits = []
    probes = []
    obligations = []
    cells = []
    error = "none"
    for i in range(f.keep):
        j = f.count - 1 if f.changed else i
        c = coeff(f, j)
        probes.append(f"({f.sites[2 * i]},false,{form(c)})")
        if i == passed:
            probes.append(f"({f.sites[2 * i + 1]},true,{form(c)})")
            bits += ["false", str(high).lower()]
            cells.append("lin " + form(c, -h if high else W + h))
            if f.wrap:
                frame = ["lin " + form(c, -2 * h if high else 2 * h), "num 1"]
            else:
                op = "-" if f.debit or (j and f.kind == "mixed") else "+"
                error = f'some (num (label "{label(f.w, op, high)}"))'
                frame = ["num 1", "msg 0", "msg 1"]
            break
        bits.append("true")
        cells.append("lin " + form(c, h))
        if f.w < 128:
            cells.append("lin " + form(c, W - h))
        if f.zero and not i:
            obligations.append(f"({f.zero[0]},{form(c)},{str(not pause).lower()})")
            if pause:
                error = 'some (num (label "pause"))'
                frame = ["num 1", "msg 0", "msg 1"]
                break
    else:
        value = "lin " + form(coeff(f, f.count - 1))
        if f.wrap:
            frame = [value, "num 0"]
        elif f.pair:
            frame = ["num 0", "lin " + form(coeff(f, 0)), value]
        else:
            frame = ["num 0", "num 0", value]
    frame.insert(0, f"rc {len(cells)}")
    args = [
        "lin " + form([int(i == j) for j in range(f.n + 1)])
        for i in reversed(range(f.n + 1))
    ]
    args.append("rc 0")
    state = f"({{fp:={array(args)},bits:={array(bits)},guards:={array(obligations)}}} : State Affine)"
    want = f"some ⟨{array(frame)},{array(cells)},{array(probes)},none,{error}⟩"
    return state, want


def formula(f):
    names = ["b"] + [f"x{i}" for i in range(f.n)]
    terms = names[1:]
    if f.kind == "reuse":
        terms.append("x0")
    if f.kind == "shared":
        terms = ["(x0+x1)"] * 2
    if f.kind == "repeat":
        terms.append("(b+x0)")
    expr = "b"
    goals = []
    for j, term in enumerate(terms):
        op = "-" if f.debit or (j and f.kind == "mixed") else "+"
        expr += op + term
        if f.n <= 8 or j == len(terms) - 1:
            goals.append(f"value {array(names)} {form(coeff(f, j))}={expr}")
    return (
        "("
        + " ".join(names)
        + " : Int) : "
        + " ∧ ".join(goals)
        + " := by\n  simp [value,dot] <;> omega"
    )


def prove(rows, large_paths=None):
    code = [(HERE.parent / f).read_text() for f in FILES] + [
        "open Checked.Signed Resolve Resolve.Cell Invoice",
        "set_option maxRecDepth 16384",
        "set_option maxHeartbeats 6000000",
    ]
    names = {
        "Invoice.equations",
        "Invoice.accepted",
        "Invoice.branch_valid",
        "Invoice.agreement",
        "Invoice.typed_sum",
        "Drift.spine",
        "Resolve.branch",
    }

    def add(name, body):
        code.extend([f"theorem {name} {body}", f"#print axioms {name}"])
        names.add(name)

    templates = paths = 0
    for key, a, b in rows:
        add("expression_" + key, formula(a))
        if b.changed:
            add(
                "margin_" + key,
                f": 0<({a.h}:Int) ∧ 2*({a.h}:Int)≤W ∧ ({a.terms}:Int)*{a.m}<{a.h} := by decide +kernel",
            )
        for arm, f in (("A", a), ("B", b)):
            if arm == "B" and (not b.changed or large_paths is not None):
                continue
            base = f"{key}_{arm}"
            code.append(f"def words_{base} : Words := {f.words}")
            if f.spine:
                expr = (
                    f"spine {f.w} {f.n} {str(f.debit).lower()} {str(f.changed).lower()}"
                )
                add(f"template_{base}", f": {expr} = words_{base} := by decide +kernel")
                templates += 1
            if large_paths is None and f.keep > 8:
                continue
            selection = (
                range(1 + 2 * f.keep + len(f.zero))
                if large_paths is None
                else large_paths
            )
            fuel = 300 if f.keep > 8 else 100
            for j in selection:
                state, want = receipt(f, j // 2, bool(j % 2), j > 2 * f.keep)
                expr = f"run words_{base} {3 if f.wrap else 4} {len(f.words)} {f.payload} {fuel} 0 {state}"
                add(f"path_{base}_{j}", f": {expr}={want} := by decide +kernel")
                paths += 1
    check_lines("\n".join(code) + "\n", names)
    return templates, paths
