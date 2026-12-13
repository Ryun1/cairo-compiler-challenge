"""Bind both checked prefixes, all failure paths and any residual to emitted words."""

from source_pairs import HERE, operations

# isort: split
from plan import W, label
from proofs import check_lines
from trace_lean import array

FILES = (
    "signed/Signed.lean",
    "signedmul/Product.lean",
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "relationcheck/Paths.lean",
    "linearmulcheck/Products.lean",
    "residualcheck/Price.lean",
)


def forms(f, flag):
    basis = [(1, 0, 0), (0, 1, 0), (0, 0, 1)]
    if f.kind == "different":
        return [
            (1, 0, 0, 0),
            (0, 1, 0, 0),
            (0, 0, 1, 0),
            (1, 1, 0, 0),
            (0, 0, 1, 1),
            (1, 1, -1, -1),
        ], ["b", "x", "y", "(b+x)", "(d+y)", "((b+x)-(d+y))"]
    if f.kind == "join" and not flag:
        return [*basis, (1, 1, 0), (0, 0, 1), (1, 1, -1)], [
            "b",
            "x",
            "y",
            "(b+x)",
            "y",
            "((b+x)-y)",
        ]
    terms = ["b", "x", "y"]
    for i, op, j in operations(f.kind, flag):
        m = 1 if op == "+" else -1
        basis.append(tuple(u + m * v for u, v in zip(basis[i], basis[j], strict=True)))
        terms.append(f"({terms[i]} {op} {terms[j]})")
    return basis, terms


def coeff(q, k=0):
    if len(q) == 4:
        return f"⟨{coeff(q[:3], k)},{q[3]}⟩"
    return "⟨" + ",".join(str(x) for x in (*q, k)) + "⟩"


def arithmetic(f, flag):
    basis, terms = forms(f, flag)
    if f.kind == "different":
        parts = [
            f"Price.value {coeff(q)} b x y d = {v}"
            for q, v in zip(basis[3:], terms[3:], strict=True)
        ]
        return (
            "(b x y d : Int) : "
            + " ∧ ".join(parts)
            + " := by\n  simp only [Price.value,eval]; omega"
        )
    goals = [
        f"eval {coeff(q)} b x y = {v}"
        for q, v in zip(basis[3:], terms[3:], strict=True)
    ]
    if f.changed:
        expected = {
            "spread": "x-y",
            "reverse": "y-x",
            "add": "x+y",
            "sum": "x+y",
            "both": "x-y",
            "double": "x+x",
            "logged": "x-y",
            "prices": "x-y",
            "deferred": "x-y",
            "swapped": "y-x",
            "fence": "x-y",
        }
        goals.append(f"{terms[-1]}={expected[f.kind]}")
    return "(b x y : Int) : " + " ∧ ".join(goals) + " := by\n  simp only [eval]; omega"


def trace(f, flag, passed, high):
    basis, _ = forms(f, flag)

    def raw(i, k=0):
        q = coeff(basis[i], k)
        return "⟨" + q + "⟩" if f.product else q

    def cell(i, k=0):
        return "lin " + raw(i, k)

    h = 1 << (f.w - 1)
    bits = []
    probes = []
    rc = []
    log = panic = "none"
    for j, (_, op, _) in enumerate(operations(f.kind, flag)[: f.keep]):
        if f.kind == "join" and not flag and j == 1:
            continue
        if f.kind == "fence" and flag and j == 1:
            panic = 'some (num (label "blocked"))'
            frame = ["num 1", "num 0", "msg 0", "msg 1"]
            break
        i = j + 3
        probes.append(f"({f.sites[2 * j]},false,{raw(i)})")
        if passed == j:
            probes.append(f"({f.sites[2 * j + 1]},true,{raw(i)})")
            bits += ["false", str(high).lower()]
            rc.append(cell(i, -h if high else W + h))
            panic = f'some (num (label "{label(f.w, op, high)}"))'
            frame = ["num 1", "num 0", "msg 0", "msg 1"]
            break
        bits.append("true")
        rc.append(cell(i, h))
        if f.w < 128:
            rc.append(cell(i, W - h))
        if f.kind == "logged" and j == 0:
            log = "some (" + cell(i) + ")"
    else:
        frame = ["num 0", cell(3), cell(4), cell(5)]
        if f.kind == "deferred":
            log = "some (" + cell(3) + ")"
    frame.insert(0, f"rc {len(rc)}")
    if f.kind == "different":
        args = ["lin ⟨⟨0,0,0,0⟩,1⟩", cell(2), cell(1), cell(0)]
    elif f.product:
        args = [f"factor {i}" for i in reversed(range(4))] + [cell(0)]
    else:
        args = [cell(i) for i in reversed(range(len(f.widths)))]
    if f.flags:
        args.insert(0, f"num {flag}")
    args.append("rc 0")
    ty = (
        "Price.Terms"
        if f.product
        else "Price.Separate"
        if f.kind == "different"
        else "Form"
    )
    start = f"({{fp:={array(args)},bits:={array(bits)}}} : State {ty})"
    outcome = f"some ⟨{array(frame)},{array(rc)},{array(probes)},{log},{panic}⟩"
    return start, outcome


def prove(rows):
    lines = [(HERE.parent / p).read_text() for p in FILES] + [
        "open Checked.Signed Resolve Resolve.Cell"
    ]
    names = {
        "Price.product",
        "Price.independent",
        "Price.narrow",
        "Price.spread",
        "Price.exception",
        "Resolve.branch",
        "Resolve.exactAdd",
        "Resolve.exactSub",
    }

    def theorem(name, rest):
        lines.extend([f"theorem {name} {rest}", f"#print axioms {name}"])
        names.add(name)

    count = 0
    w = rows[0][1].w
    n = 1 << (w // 2 - 1)
    h = 1 << (w - 1)
    theorem(
        f"margins_{w}",
        f": 2≤({n}:Int) ∧ 2*({n}:Int)≤{h} ∧ ({h}:Int)=2*({n}*{n}) ∧ 2*({h}:Int)≤W := by decide +kernel",
    )
    for key, a, b in rows:
        for flag in range(1 + a.flags):
            theorem(f"source_{key}_{flag}", arithmetic(b, flag))
        for arm, f in (("A", a), ("B", b)):
            if arm == "B" and not f.changed:
                continue
            name = f"words_{key}_{arm}"
            lines.append(f"def {name} : Words := {f.words}")
            for flag in range(1 + f.flags):
                for status in range(1 + 2 * f.keep):
                    if (f.kind == "fence" and flag and status > 2) or (
                        f.kind == "join" and not flag and status in (2, 3)
                    ):
                        continue
                    start, want = trace(f, flag, status // 2, bool(status % 2))
                    theorem(
                        f"trace_{key}_{arm}_{flag}_{status}",
                        f": run {name} 5 {f.log_site} {f.payload} 104 0 {start} = {want} := by decide +kernel",
                    )
                    count += 1
    check_lines("\n".join(lines) + "\n", names)
    return count
