"""Generate closed kernel checks for actual images and signed magnitude bounds."""

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from kernels import examples, expected
from record import HERE, TEMP

FILES = (
    "signed/Signed.lean",
    "signedmul/Product.lean",
    "wideproduct/Magnitude.lean",
    "signedcheck/Encoding.lean",
    "signedcheck/Templates.lean",
    "signedjoincheck/Paths.lean",
    "signedmulcheck/Products.lean",
    "wideproductcheck/Limbs.lean",
    "wideproductcheck/Helper.lean",
)


@dataclass(frozen=True)
class Term:
    text: str
    low: int
    high: int

    def interval(self):
        return f"(⟨{self.low},{self.high}⟩ : Signed.Range)"


def sym(v):
    return Term(f"(.imm ({v}))", v, v) if type(v) is int else v


def arg(i, ty):
    n = int(ty[1:])
    a, b = (-(1 << (n - 1)), 1 << (n - 1)) if ty.startswith("i") else (0, 1 << n)
    return Term(f"(.arg {i})", a, b - 1)


def certificate(name, case, flags, words):
    args = [arg(i, t) for i, t in enumerate(case.inputs)]
    slots = args + [sym(bit) for bit in flags]
    call_args = "[" + ", ".join(x.text for x in reversed(slots)) + "]"
    assumptions = [
        f"(_a{i}: {s.low} ≤ f {i} ∧ f {i} ≤ {s.high})" for i, s in enumerate(args)
    ]
    obligations = []
    pairs = []
    goals = []
    proofs = []
    prior = []

    def op(left, kind, right):
        # A commuted literal is emitted as the immediate RHS.
        if type(left) is int and kind == "m":
            left, right = right, left
        x, y = sym(left), sym(right)
        if kind != "m":
            op_name = "add" if kind == "a" else "sub"
            prior.append(y if case.kind == "dot" else x)
            return Term(f"(.{op_name} {x.text} {y.text})", 0, 0)
        products = [a * b for a in (x.low, x.high) for b in (y.low, y.high)]
        i = len(slots) + len(pairs)
        z = Term(f"(.arg {i})", min(products), max(products))
        pairs.append(f"({x.text},{y.text})")
        assumptions.append(f"(p{i}: f {i} = math f {x.text} * math f {y.text})")
        eq = (
            f"Signed.signedMagnitude (math f {x.text}) (math f {y.text}) = some (f {i})"
        )
        goals.append(eq)
        proofs.append(f"b{i}.1")
        obligations.append(
            f"  have b{i} : {eq} ∧ ({z.low} ≤ f {i} ∧ f {i} ≤ {z.high}) := by\n"
            f"    rw [p{i}]\n"
            f"    have s := Signed.eliminate (math f {x.text}) (math f {y.text}) {x.interval()} {y.interval()} {z.interval()}\n"
            f"      (by simp only [Signed.inside, math]; omega)\n"
            f"      (by simp only [Signed.inside, math]; omega)\n"
            f"      (by unfold Signed.rectangle Signed.inside; decide +kernel)\n"
            f"      (by unfold Signed.subset; decide +kernel)\n"
            f"    exact ⟨s.1,s.2.1⟩"
        )
        return z

    proof = name + "_" + "".join(map(str, flags))
    mode = case.modes[1]
    if mode == "ms":
        # Validate the full partly lowered caller, including preservation
        # of the failed checked multiplication and subtraction. Prove
        # safety only of the first bounded product, never the suffix.
        value = op(args[0], "m", args[1])
        out = f".direct (.imm 0) (.imm 0) {value.text}"
        image = (
            f"Checked.Wide.partialProduct {str(case.kind == 'mixed').lower()} = {words}"
        )
    else:
        result = expected(case, args, flags, op)
        if mode:
            out = f".checked 128 {str(case.pair).lower()} {prior[-1].text} {result[-1].text}"
            shape = {"escape": "pair", "dot": "dot"}[case.kind]
        else:
            first = result[0] if case.pair else sym(0)
            out = f".direct (.imm 0) {first.text} {result[-1].text}"
            shape = "plain"
        factors = "[" + ",".join(pairs) + "]"
        image = f"Checked.Products.run {call_args} 128 .{shape} 64 {words} [] [] = some ({factors},{out})"
    code = (
        f"theorem emit_{proof} : {image} := by decide +kernel\n#print axioms emit_{proof}\n"
        f"theorem safe_{proof} (f : Nat → Int) {' '.join(assumptions)} : Safe {1 << 127} f ({out}) ∧ {' ∧ '.join(goals)} := by\n"
        + "\n".join(obligations)
        + f"\n  refine ⟨?_,{','.join(proofs)}⟩\n  simp only [Safe, Typed, Fits, math]\n  omega\n#print axioms safe_{proof}"
    )
    return proof, code


def script(group, helpers, cases=None):
    code = [(HERE.parent / p).read_text() for p in FILES] + ["open Checked.Join"]
    names = {
        "Signed.eliminate",
        "Checked.Limbs.combine",
        "Checked.Limbs.complete",
        "Checked.Limbs.window",
        "Checked.Limbs.magnitude",
        "Checked.Limbs.overflow",
    }
    for kind, words in helpers.items():
        title = "helper_" + (kind or "base")
        names.add(title)
        code.append(
            f'theorem {title} : Checked.Wide.helper "{kind}" = {words} := by decide +kernel\n#print axioms {title}'
        )
    for name, case in (cases or examples()).items():
        if case.modes[0] == case.modes[1]:
            continue
        for flags in case.paths():
            key, line = certificate(name, case, flags, group[name]["words"])
            names.update(["emit_" + key, "safe_" + key])
            code.append(line)
    return names, "\n".join(code) + "\n"


def prove(group, helpers, cases=None):
    names, code = script(group, helpers, cases)
    with TemporaryDirectory(dir=TEMP) as tmp:
        path = Path(tmp) / "Images.lean"
        path.write_text(code)
        result = subprocess.run(
            ["lean", "-M2500", "-j2", "-DwarningAsError=true", path],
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
        if not names <= printed:
            raise ValueError(f"proof mismatch: {names - printed}")
    return len([n for n in names if n.startswith("emit_")])
