"""Check symbolic returns by kernel evaluation of the raw program for each path."""

import re
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from paths import examples, expected
from record import HERE, TEMP


class Expr(str):
    def __add__(self, rhs):
        return combine(self, "+", rhs)

    def __sub__(self, rhs):
        return combine(self, "-", rhs)


def term(x):
    if type(x) is int:
        return Expr(f"(.imm ({x}))")
    return x


def combine(x, op, y):
    name = {"+": "add", "-": "sub"}[op]
    return Expr(f"(.{name} {term(x)} {term(y)})")


def theorem(name, ex, flags, words):
    args = [Expr(f"(.arg {i})") for i in range(len(ex.inputs))]
    call_args = "[" + ", ".join(reversed(args + [term(b) for b in flags])) + "]"
    pair = str(ex.pair).lower()
    prior = []

    def checked(x, op, y):
        prior.append(x if ex.pair else y)
        return combine(x, op, y)

    result = expected(ex, args, flags, combine, checked)
    if prior:
        [first] = prior
        out = f".checked {ex.width} {pair} {first} {result[-1]}"
    else:
        first = result[0] if ex.pair else term(0)
        out = f".direct (.imm 0) {first} {result[-1]}"
    proof = f"emit_{name}_" + "".join(map(str, flags))
    code = (
        f"theorem {proof} : run {call_args} {ex.width} {pair} 64 {words} [] = some ({out}) "
        f":= by decide +kernel\n#print axioms {proof}"
    )
    assumptions = []
    for i, ty in enumerate(ex.inputs):
        w = int(ty[1:])
        lo, hi = (-(1 << (w - 1)), 1 << (w - 1)) if ty.startswith("i") else (0, 1 << w)
        assumptions.append(f"(h{i} : {lo} ≤ f {i} ∧ f {i} < {hi})")
    code += (
        f"\ntheorem safe_{proof} (f : Nat → Int) {' '.join(assumptions)} : "
        f"Safe {1 << (ex.width - 1)} f ({out}) := by\n"
        f"  simp only [Safe, Typed, Fits, math]\n  omega\n#print axioms safe_{proof}"
    )
    return proof, code


def script(group):
    base = HERE.parent / "signedcheck"
    code = [
        p.read_text()
        for p in [base / "Encoding.lean", base / "Templates.lean", HERE / "Paths.lean"]
    ] + ["open Checked.Join"]
    names = {"Checked.Join.value", "Checked.Join.solve"}
    names |= {
        "Checked.Signed." + n
        for n in ["forward", "backward", "injective", "paths", "flags"]
    }
    for name, ex in examples().items():
        if ex.shape.before == ex.shape.after:
            continue
        for flags in ex.paths():
            key, line = theorem(name, ex, flags, group[name]["words"])
            names.update([key, "safe_" + key])
            code.append(line)
    return names, "\n".join(code) + "\n"


def prove(group):
    names, code = script(group)
    with TemporaryDirectory(dir=TEMP) as tmp:
        path = Path(tmp) / "Images.lean"
        path.write_text(code)
        result = subprocess.run(
            ["lean", "-M2000", "-j2", "-DwarningAsError=true", path],
            text=True,
            capture_output=True,
            timeout=120,
            check=False,
        )
        if result.returncode:
            raise ValueError(result.stdout[-1300:] + result.stderr[-500:])
        printed = set()
        for line in result.stdout.splitlines():
            if m := re.fullmatch(r"'(.*)' does not depend on any axioms", line):
                printed.add(m[1])
                continue
            m = re.fullmatch(r"'(.*)' depends on axioms: \[(.*)\]", line)
            if not m or not set(m[2].split(", ")) <= {
                "propext",
                "Classical.choice",
                "Quot.sound",
            }:
                raise ValueError("unexpected axiom")
            printed.add(m[1])
        if printed != names:
            raise ValueError("missing proof")
    return len([n for n in names if n.startswith("emit_")])
