"""Generate distinct symbolic traces for all merged and unmerged checks."""

import re
import subprocess
import tempfile
from pathlib import Path

from products_cases import HERE
from series import CANCEL, formulas

# isort: split
from plan import W, label
from trace_lean import array

FILES = (
    "signed/Signed.lean",
    "signedmul/Product.lean",
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "relationcheck/Paths.lean",
    "linearmulcheck/Products.lean",
)
TEMP = HERE.parent.parent / "workspace/linearmulcheckrun"


def trace(f, flag, passed, high):
    sites = [pc for pc, i in f.code.items() if i.flags == 2566]
    _, _, ans, out = formulas(f.kind, flag)
    bits = []
    probes = []
    rc = []
    error = log = "none"
    h = 1 << (f.w - 1)
    for i, (op, term) in enumerate(f.checks(flag)):
        probes.append(f"({sites[2 * i]},false,{term.lean()})")
        if i == passed:
            bits += ["false", str(high).lower()]
            probes.append(f"({sites[2 * i + 1]},true,{term.lean()})")
            rc.append("lin " + term.lean(-h if high else W + h))
            error = f'some (num (label "{label(f.w, op, high)}"))'
            frame = ["num 1", "msg 0", "msg 1"]
            break
        bits.append("true")
        rc.append("lin " + term.lean(h))
        if f.w < 128:
            rc.append("lin " + term.lean(W - h))
    else:
        frame = ["num 0", "lin " + ans.lean(), "lin " + out.lean()]
        if f.kind == "logged":
            log = f"some (lin {out.lean()})"
    if f.has_rc:
        frame.insert(0, f"rc {len(rc)}")
    flag_expr = f"(some {flag})" if f.flags else "none"
    state = f"Monomial.start {flag_expr} {array(bits)} {str(f.has_rc).lower()}"
    want = f"some ⟨{array(frame)},{array(rc)},{array(probes)},{log},{error}⟩"
    return state, want


def arithmetic(f, flag):
    xy, uv, ans, out = formulas(f.kind, flag)
    terms = [ans, out]
    if f.kind == "prefix":
        terms.append(xy + uv)
    goals = [f"Monomial.eval {t.lean()} x y u v = {t.display}" for t in terms]
    if f.kind in CANCEL:
        goals.append(f"{ans.display} = x*y")
    return " ∧ ".join(goals) + " := by\n  simp [Monomial.eval,Int.mul_comm] <;> omega"


def script(rows):
    code = [(HERE.parent / p).read_text() for p in FILES] + [
        "open Checked.Signed Resolve Resolve.Cell"
    ]
    names = {
        "Monomial." + n
        for n in (
            "exactAdd",
            "exactSub",
            "exactProduct",
            "rectangle",
            "envelopes",
            "cancel",
            "top",
            "dot",
            "paired",
        )
    } | {"Resolve.branch", "Checked.Signed.flags"}

    def proof(name, rest):
        names.add(name)
        code.extend([f"theorem {name} {rest}", f"#print axioms {name}"])

    for key, a, b in rows:
        if b.kind == "wide":
            continue
        n, h = 1 << (a.s - 1), 1 << (a.w - 1)
        proof(
            f"margin_{key}",
            f": 2≤({n}:Int) ∧ ({h}:Int)=2*({n}*{n}) ∧ 2*({h}:Int)≤W := by decide +kernel",
        )
        for flag in range(1 + a.flags):
            proof(f"formula_{key}_{flag}", "(x y u v : Int) : " + arithmetic(a, flag))
        for arm, f in zip("AB", (a, b), strict=True):
            if arm == "B" and not f.changed:
                continue
            alias = f"image_{key}_{arm}"
            code.append(f"def {alias} : Words := {f.words}")
            for flag in range(1 + f.flags):
                for j in range(2 * f.keep + 1):
                    start, want = trace(f, flag, j // 2, bool(j % 2))
                    expr = f"run {alias} {3 + int(f.has_rc)} {f.log_site} {f.payload} 116 0 ({start})"
                    proof(
                        f"path_{key}_{arm}_{flag}_{j}",
                        f": {expr} = {want} := by decide +kernel",
                    )
    return names, "\n".join(code) + "\n"


def check(rows):
    names, code = script(rows)
    TEMP.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TEMP) as tmp:
        path = Path(tmp) / "Quadratic.lean"
        path.write_text(code)
        run = subprocess.run(
            ["lean", "-M2500", "-j2", "-DwarningAsError=true", path],
            text=True,
            capture_output=True,
            timeout=300,
            check=False,
        )
        if run.returncode:
            pos = max(0, run.stdout.find("error") - 50)
            raise ValueError(run.stdout[pos : pos + 1050] + run.stderr[:300])
        seen = set()
        for line in run.stdout.splitlines():
            if m := re.fullmatch(r"'(.*)' does not depend on any axioms", line):
                seen.add(m[1])
                continue
            m = re.fullmatch(r"'(.*)' depends on axioms: \[(.*)\]", line)
            if not m or not set(m[2].split(", ")) <= {
                "propext",
                "Classical.choice",
                "Quot.sound",
            }:
                raise ValueError("unexpected axiom")
            seen.add(m[1])
        if names - seen:
            raise ValueError(f"missing theorems {names - seen}")
    return sum(n.startswith("path_") for n in names)
