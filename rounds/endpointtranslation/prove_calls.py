"""Check symbolic paths for the actual checked and wrapping edges."""

from callers import HERE

# isort: split
from proofs import check_lines
from word_cases import W

FILES = (
    "signed/Signed.lean",
    "signedmul/Product.lean",
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "relationcheck/Paths.lean",
    "linearmulcheck/Products.lean",
    "endpointcheck/Endpoint.lean",
    "endpointtranslation/Callers.lean",
)


def array(xs):
    return "[" + ",".join(xs) + "]"


def expr(ex, shift=0, restored=False):
    if not ex.product:
        return f"⟨1,0,0,{ex.bias + shift}⟩"
    yu = int(not restored and ex.kind == "shared")
    uv = int(not restored and not yu)
    return f"⟨1,0,0,{yu},0,0,{uv},{shift}⟩"


def symbolic(f, status):
    ex = f.ex
    h = ex.h
    args = (
        [f"factor {i}" for i in reversed(range(ex.arity))]
        if ex.product
        else ["lin ⟨1,0,0,0⟩"]
    )
    checks = []
    probes = []
    bits = []
    guards = []
    if f.has_rc:
        args.append("rc 0")
        probes.append(f"({f.sites[0]},false,{expr(ex)})")
        if status == 0:
            bits.append("true")
            checks.append("lin " + expr(ex, h))
            if ex.w < 128:
                checks.append("lin " + expr(ex, W - h))
        else:
            bits += ["false", str(status == 2).lower()]
            probes.append(f"({f.sites[1]},true,{expr(ex)})")
            checks.append("lin " + expr(ex, -h if status == 2 else W + h))
    else:
        guards.append(f"({f.jnz[0]},{expr(ex, -ex.limit)},{str(status == 0).lower()})")
    error = "none"
    if ex.pair:
        if not status:
            value = "lin " + expr(ex)
        elif f.has_rc:
            value = "lin " + expr(ex, -2 * h if status == 2 else 2 * h)
        else:
            value = f"num ({-h if status == 2 else h - 1})"
        frame = (["num 0"] if ex.tagged else []) + [
            value,
            "num " + str(int(status != 0)),
        ]
    elif status:
        error = f'some (num (label "{ex.message(status == 2)}"))'
        frame = ["num 1", "msg 0", "msg 1"]
    else:
        frame = ["num 0", "num 0", "lin " + expr(ex, restored=ex.kind == "restore")]
    if f.has_rc:
        frame.insert(0, f"rc {len(checks)}")
    ty = "Monomial.Quad" if ex.product else "Form"
    state = f"({{fp:={array(args)},bits:={array(bits)},guards:={array(guards)}}} : State {ty})"
    outcome = f"some ⟨{array(frame)},{array(checks)},{array(probes)},none,{error}⟩"
    return state, outcome


def arithmetic(ex):
    w = f"0<({ex.h}:Int) ∧ 2*({ex.h}:Int)≤W"
    if ex.product:
        w += f" ∧ 2≤({ex.n}:Int) ∧ ({ex.h}:Int)=2*({ex.n}:Int)*{ex.n}"
    return w


def source(name, ex):
    h, n = ex.h, ex.n
    upper = str(ex.upper).lower()
    if ex.product:
        shared = ex.kind == "shared"
        vars = "x y u" if shared else "x y u v"
        params = "x y u 0" if shared else vars
        args = "x y y u" if shared else vars
        bounds = " ".join(f"(h{v} : Monomial.fit {n} {v})" for v in vars.split())
        facts = " ".join("h" + v for v in args.split())
        src = "x*y+y*u" if shared else "x*y+u*v"
        one = f"exact Endpoint.dot {args} {n} {h} (by decide +kernel) (by decide +kernel) {facts}"
        evaluate = "Monomial.eval"
    else:
        vars = "x"
        params = "x 0 0"
        bounds = f"(hx : -{n}≤x ∧ x<{n})"
        src = f"x+({ex.bias})"
        one = "simp [Endpoint.One]; omega"
        evaluate = "Resolve.eval"
    formula = f"Callers.Corresponds {upper} {h} ({src}) ({evaluate} {expr(ex)} {params}) ({evaluate} {expr(ex, -ex.limit)} {params})"
    return f"""theorem {name} ({vars} : Int) {bounds} : {formula} := by
  apply Callers.operands
  · decide +kernel
  · {one}
  · simp [{evaluate}] <;> omega
  · simp [{evaluate}, Endpoint.boundary] <;> omega
#print axioms {name}"""


def prove(rows):
    lines = [(HERE.parent / p).read_text() for p in FILES] + [
        "open Checked.Signed Resolve Resolve.Cell"
    ]
    names = {
        "Callers.offset",
        "Callers.wrappedAPI",
        "Callers.restore",
        "Endpoint.oneBit",
        "Endpoint.dot",
        "Endpoint.wrapped",
        "Resolve.branch",
    }

    def add(name, formula):
        lines.extend(
            [
                f"theorem {name} : {formula} := by decide +kernel",
                f"#print axioms {name}",
            ]
        )
        names.add(name)

    count = 0
    for key, a, b in rows:
        add("margin_" + key, arithmetic(a.ex))
        if a.ex.changed:
            names.add("source_" + key)
            lines.append(source("source_" + key, a.ex))
        for arm, f in (("A", a), ("B", b)):
            if arm == "B" and not f.ex.changed:
                continue
            base = f"{key}_{arm}"
            lines.append(f"def words_{base} : Words := {f.words}")
            for status in [0, 1, 2] if f.has_rc else [0, 2 if f.ex.upper else 1]:
                state, outcome = symbolic(f, status)
                add(
                    f"trace_{base}_{status}",
                    f"run words_{base} {f.length} {len(f.words)} {f.payload} 64 0 {state} = {outcome}",
                )
                count += 1
    check_lines("\n".join(lines) + "\n", names)
    return count
