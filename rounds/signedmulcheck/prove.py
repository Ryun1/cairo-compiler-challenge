"""Bind decoded factors and checked suffixes to arithmetic obligations."""

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from cases import examples, expected
from record import HERE, TEMP

DEPENDENCIES = (
    "signed/Signed.lean",
    "signedmul/Product.lean",
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "signedjoincheck/Paths.lean",
    "signedmulcheck/Products.lean",
)


@dataclass(frozen=True)
class Sym:
    text: str
    lo: int
    hi: int

    def interval(self):
        return f"(⟨{self.lo},{self.hi}⟩ : Signed.Range)"


def sym(v):
    return Sym(f"(.imm ({v}))", v, v) if type(v) is int else v


def symbol(i, ty):
    w = int(ty[1:])
    lo, hi = (-(1 << (w - 1)), 1 << (w - 1)) if ty.startswith("i") else (0, 1 << w)
    return Sym(f"(.arg {i})", lo, hi - 1)


def certificate(name, case, flags, words):
    args = [symbol(i, t) for i, t in enumerate(case.inputs)]
    slots = args + [sym(bit) for bit in flags]
    call_args = "[" + ", ".join(x.text for x in reversed(slots)) + "]"
    assumptions = [
        f"(_a{i}: {s.lo} ≤ f {i} ∧ f {i} ≤ {s.hi})" for i, s in enumerate(args)
    ]
    obligations = []
    pairs = []
    prior = []

    def op(left, kind, right):
        x, y = sym(left), sym(right)
        if kind != "m":
            op_name = "add" if kind == "a" else "sub"
            prior.append(y if case.kind == "dot" else x)
            # All three retained additions are terminal. The rest of the
            # result bounds are proved on the expression, not trusted here.
            return Sym(f"(.{op_name} {x.text} {y.text})", 0, 0)
        products = [a * b for a in (x.lo, x.hi) for b in (y.lo, y.hi)]
        i = len(slots) + len(pairs)
        z = Sym(f"(.arg {i})", min(products), max(products))
        pairs.append(f"({x.text},{y.text})")
        assumptions.append(f"(p{i}: f {i} = math f {x.text} * math f {y.text})")
        obligations.append(
            f"  have b{i} : {z.lo} ≤ f {i} ∧ f {i} ≤ {z.hi} := by\n"
            f"    rw [p{i}]\n"
            f"    exact Signed.corners _ _ {x.interval()} {y.interval()} {z.interval()}\n"
            f"      (by simp only [Signed.inside, math]; omega)\n"
            f"      (by simp only [Signed.inside, math]; omega)\n"
            f"      (by unfold Signed.rectangle Signed.inside; decide +kernel)"
        )
        return z

    result = expected(case, args, flags, op)
    if case.retained:
        last = result[0] if case.kind == "live" else result[-1]
        out = f".checked {case.width} {str(case.pair).lower()} {prior[-1].text} {last.text}"
        mode = {"escape": "pair", "dot": "dot", "live": "live"}[case.kind]
    else:
        first = result[0] if case.pair else sym(0)
        out = f".direct (.imm 0) {first.text} {result[-1].text}"
        mode = "plain"
    proof = name + "_" + "".join(map(str, flags))
    factors = "[" + ",".join(pairs) + "]"
    goal = f"Safe {1 << (case.width - 1)} f ({out})"
    if mode == "dot":
        # Two minimal signed products stay strictly above the lower
        # endpoint. Only upper overflow is reachable on this suffix.
        goal += f" ∧ -{1 << (case.width - 1)} < math f {result[-1].text}"
    code = (
        f"theorem emit_{proof} : Checked.Products.run {call_args} {case.width} .{mode} 64 {words} [] [] = some ({factors},{out}) "
        f":= by decide +kernel\n#print axioms emit_{proof}\n"
        f"theorem safe_{proof} (f : Nat → Int) {' '.join(assumptions)} : {goal} := by\n"
        + "\n".join(obligations)
        + f"\n  simp only [Safe, Typed, Fits, math]\n  omega\n#print axioms safe_{proof}"
    )
    return proof, code


def script(group):
    code = [(HERE.parent / p).read_text() for p in DEPENDENCIES] + ["open Checked.Join"]
    names = set(re.findall(r"^#print axioms (\S+)$", "\n".join(code), re.MULTILINE))
    names = {
        k
        if "." in k
        else "Checked.Products." + k
        if k in ("mul", "narrow")
        else "Checked.Join." + k
        if k in ("value", "solve")
        else "Checked.Signed." + k
        for k in names
    }
    for name, case in examples().items():
        if case.control:
            continue
        for flags in case.paths():
            key, line = certificate(name, case, flags, group[name]["words"])
            names.update(["emit_" + key, "safe_" + key])
            code.append(line)
    return names, "\n".join(code) + "\n"


def prove(group):
    names, code = script(group)
    with TemporaryDirectory(dir=TEMP) as tmp:
        path = Path(tmp) / "Images.lean"
        path.write_text(code)
        result = subprocess.run(
            ["lean", "-M2400", "-j2", "-DwarningAsError=true", path],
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
            raise ValueError(f"proof set mismatch: {printed ^ names}")
    return len([n for n in names if n.startswith("emit_")])
