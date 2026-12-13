"""Verify the observed arithmetic and exact guard, RC, log and panic paths."""

import re
import subprocess
import tempfile
from pathlib import Path

from collect import HERE, TEMP
from plan import W, label, pattern

PRELUDE = (
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "relationcheck/Paths.lean",
)
ORDER = ("exactAdd", "exactSub", "branch", "bias")
BASES = [(1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0)]


def lin(f):
    return "lin ⟨" + ",".join(map(str, f)) + "⟩"


def array(items):
    return "[" + ",".join(items) + "]"


def source(flow, flag):
    expressions = ["a", "b", "c"]
    forms = BASES.copy()
    for left, op, right in pattern(flow.kind, flag):
        expressions.append(f"({expressions[left]} {op} {expressions[right]})")
        forms.append(
            tuple(
                x + y if op == "+" else x - y
                for x, y in zip(forms[left], forms[right], strict=True)
            )
        )
    return expressions, forms


def math(flow, flag):
    expr, forms = source(flow, flag)
    names = f"arithmetic_{flow.kind}_{int(flag)}"
    prefix = 3 + flow.keep

    def fits(i):
        return f"(-h ≤ {expr[i]} ∧ {expr[i]} < h)"

    goals = [
        f"eval ⟨{','.join(map(str, v))}⟩ a b c = {e}"
        for e, v in zip(expr, forms, strict=True)
    ]
    # Guard premises only mention operands already known to fit.
    for i, (left, _, right) in enumerate(pattern(flow.kind, flag)[: flow.keep], 3):
        goals.append(
            f"({fits(left)} → {fits(right)} → -2*h ≤ {expr[i]} ∧ {expr[i]} < 2*h)"
        )
    for i, x in enumerate(expr[prefix:], prefix):
        # A single dominating earlier result must be a typed witness.
        j = forms[:prefix].index(forms[i])
        goals.append(f"({x} = {expr[j]} ∧ ({fits(j)} → {fits(i)}))")
    code = (
        f"theorem {names} (a b c h : Int) :\n  "
        + " ∧\n  ".join(goals)
        + " := by\n  simp only [eval]\n  omega"
    )
    return names, code


def receipt(flow, flag, passed, high):
    _, forms = source(flow, flag)
    cells = []
    sites = [pc for pc, op in flow.code.items() if op.flags == 2566]
    probes = []
    bits = []
    h = 1 << (flow.w - 1)
    error = "none"
    logged = "none"
    for i, (_, op, _) in enumerate(pattern(flow.kind, flag)[: flow.keep]):
        a, b, c, _ = forms[3 + i]

        def shifted(n, a=a, b=b, c=c):
            return lin((a, b, c, n))

        probes.append(f"({sites[2 * i]},false,⟨{a},{b},{c},0⟩)")
        if i == passed:
            probes.append(f"({sites[2 * i + 1]},true,⟨{a},{b},{c},0⟩)")
            bits += ["false", str(high).lower()]
            cells.append(shifted(-h if high else W + h))
            msg = label(flow.w, op, high)
            error = f'some (num (label "{msg}"))'
            output = ["num 1"] + ["num 0"] * (flow.n - 2) + ["msg 0", "msg 1"]
            break
        bits.append("true")
        cells.append(shifted(h))
        if flow.w < 128:
            cells.append(shifted(W - h))
        if flow.flags:
            logged = f"some ({lin(forms[3])})"
    else:
        out = forms[3:]
        if flow.flags:
            out = [out[1], out[2], out[0]]
        output = ["num 0"] + list(map(lin, out))
    frame = [f"rc {len(cells)}"] + output
    ctl = f"(some {int(flag)})" if flow.flags else "none"
    return (
        f"{ctl} {array(bits)}",
        f"some ⟨{array(frame)},{array(cells)},{array(probes)},{logged},{error}⟩",
    )


def script(rows):
    code = [(HERE.parent / p).read_text() for p in PRELUDE] + [
        "open Resolve Resolve.Cell Checked.Signed"
    ]
    names = {f"Resolve.{n}" for n in ORDER} | {
        "Checked.Signed.flags",
        "Checked.Signed.paths",
    }

    def proof(name, line):
        names.add(name)
        code.extend([line, f"#print axioms {name}"])

    for key, a, b in rows:
        for flag in range(1 + b.flags):
            title, line = math(b, flag)
            proof(title, line)
        for arm, f in zip("AB", (a, b), strict=True):
            if arm == "B" and b.keep == a.keep:
                continue
            image = f"image_{key}_{arm}"
            code.append(f"def {image} : Words := {f.words}")
            for flag in range(1 + f.flags):
                for j in range(2 * f.keep + 1):
                    passed = j // 2
                    args, want = receipt(f, flag, passed, bool(j % 2))
                    n = f"path_{key}_{arm}_{flag}_{j}"
                    expr = f"run {image} {f.n + 2} {f.log_site} {f.payload} 128 0 (start {args})"
                    proof(n, f"theorem {n} : {expr} = {want} := by decide +kernel")
    return names, "\n".join(code) + "\n"


def check(rows):
    names, code = script(rows)
    TEMP.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=TEMP) as temp:
        f = Path(temp) / "Proof.lean"
        f.write_text(code)
        p = subprocess.run(
            ["lean", "-M2500", "-j2", "-DwarningAsError=true", f],
            text=True,
            capture_output=True,
            timeout=300,
            check=False,
        )
        if p.returncode:
            pos = max(0, p.stdout.find("error") - 50)
            raise ValueError(p.stdout[pos : pos + 950] + p.stderr[:300])
        seen = set()
        for line in p.stdout.splitlines():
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
            raise ValueError(f"missing proofs {names - seen}")
    return sum(k.startswith("path_") for k in names)
