"""Bind the retained Staking class to the all-path Lean symbolic model."""

import argparse
import hashlib
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DYNAMIC = HERE.parent / "divisioncheck"
sys.path.insert(1, str(DYNAMIC))
from capture_class import digest, read
from dynamic_window import P, deref, from_row, register, require
from staking_word import ENTRY, PINS
from verify_dynamic import LIBRARY, check_proof

EVIDENCE = "61da963cb4f7d87b62ec9b7ef728b59ec130944e59ff564592b4b834de2c4f56"


def render(values):
    return "[" + ",".join(map(str, values)) + "]"


def immediate(value):
    require(set(value) == {"Immediate"}, "immediate operand")
    n = int(value["Immediate"], 16)
    require(-P < n < P, "noncanonical immediate")
    return n % P


def recipe(pc, record, windows):
    [op] = record
    h = record[op]
    if op == "AllocSegment":
        require(set(h) == {"dst"}, "allocation")
        return f".allocate {register(h['dst']).lean()}"
    if op == "TestLessThanOrEqual":
        require(
            set(h) == {"lhs", "rhs", "dst"} and set(h["rhs"]) == {"BinOp"}, "comparison"
        )
        add = h["rhs"]["BinOp"]
        require(set(add) == {"op", "a", "b"} and add["op"] == "Add", "bias")
        return (
            f".shifted {immediate(h['lhs'])} {register(add['a']).lean()} "
            f"{immediate(add['b'])} {register(h['dst']).lean()}"
        )
    if op == "TestLessThan":
        require(set(h) == {"lhs", "rhs", "dst"}, "comparison")
        return f".less {deref(h['lhs']).lean()} {immediate(h['rhs'])} {register(h['dst']).lean()}"
    require(
        op == "DivMod" and set(h) == {"lhs", "rhs", "quotient", "remainder"}, "division"
    )
    if "Deref" in h["rhs"]:
        return f".division ({windows[pc].lean()})"
    return (
        f".limbs {deref(h['lhs']).lean()} {immediate(h['rhs'])} "
        f"{register(h['quotient']).lean()} {register(h['remainder']).lean()}"
    )


def capture():
    data = read()
    require(digest(data) == EVIDENCE, "wrong input")
    artifact = data["class"]
    words = [int(w, 16) for w in artifact["bytecode"]]
    hints = artifact["hints"]
    segments = {}
    visited = set()
    for index, start in PINS.items():
        require(data["functions"][index][2] == start, "function offset")
        size = artifact["bytecode_segment_lengths"][index]
        segments[start] = words[start : start + size]
        visited.update(range(start, start + size))
    require(len(visited) == 243, "wrong segment coverage")
    windows = {
        row["pc"]: from_row(row, words, hints)
        for row in data["rows"]
        if row["pc"] in visited
    }
    require(len(windows) == 6, "incomplete division sites")
    selected = {}
    for pc, items in hints:
        if pc in visited:
            [hint] = items
            require(pc not in selected, "duplicate hint")
            selected[pc] = recipe(pc, hint, windows)
    require(windows.keys() <= selected.keys(), "missing dynamic hint")
    return segments, selected


def module(segments, hints):
    chunks = render(f"⟨{p},{render(v)}⟩" for p, v in segments.items())
    sites = render(f"({p},{r})" for p, r in hints.items())
    return f"""import Changes
open Weight
set_option maxRecDepth 8000
set_option maxHeartbeats 3000000
def actual : Image := ⟨{chunks},{sites}⟩
def script := walk actual 140 (initial {ENTRY})
"""


# Real offsets in the selected functions. Flip bits in both operands
# and immediates, including two paths no ordinary typed input reaches.
KERNEL_MUTANTS = {
    "spanLength": (38599, 0),
    "panicPayload": (54987, 0),
    "zeroTarget": (69573, 0),
    "firstWeight": (69603, 0),
    "recombine": (69614, 16),
    "maxLimb": (69627, 0),
    "padding": (69650, 0),
    "capRC": (69661, 32),
    "secondGuard": (69667, 0),
    "contradiction": (69728, 63),
    "sumOperand": (69765, 16),
    "returnTag": (69779, 0),
}

DECLARATIONS = """
theorem entire : Weight.Certified actual :=
  Weight.certify _ (by decide +kernel) (by decide +kernel) (by decide +kernel)
#print axioms entire

-- Additional executable checks, outside the trusted theorem.
#eval show IO Unit from do
  unless corresponds actual do throw (IO.userError "positive failed")
  unless (trials actual).length = 486 do throw (IO.userError "coverage")
  let (words,hints) := escaped actual
  unless words.isEmpty && hints.isEmpty do throw (IO.userError "accepted mutation")
"""


def source():
    segments, hints = capture()
    out = module(segments, hints) + DECLARATIONS
    for name, (pc, bit) in KERNEL_MUTANTS.items():
        out += f"""
theorem {name} : corresponds (change actual {pc} {bit}) = false := by decide +kernel
#print axioms {name}
"""
    return out


def prove():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        domain = root / "Domain.lean"
        domain.write_text("\n".join((HERE.parent / p).read_text() for p in LIBRARY))
        check_proof(root, domain, set())
        for name, labels in (
            ("Facts", {"all", "honest"}),
            ("Decode", {"interpret", "checks", "fresh"}),
            ("Typed", {"typed", "certify"}),
            ("Stake", {"Stake.power", "Stake.split_exact"}),
        ):
            check_proof(
                root, DYNAMIC / (name + ".lean"), {"Dynamic." + v for v in labels}
            )
        for name, labels in (
            ("Spec", {"summarize"}),
            ("Walk", set()),
            ("Math", {"term", "verified", "limitChecks"}),
            ("Sound", {"lower_division", "all_covered"}),
            ("Meter", {"account", "bounded", "peak"}),
            ("Scope", {"certify"}),
            ("Changes", set()),
        ):
            check_proof(root, HERE / (name + ".lean"), {"Weight." + v for v in labels})
        label_set = {"entire"} | KERNEL_MUTANTS.keys()
        proof = root / "Function.lean"
        proof.write_text(source())
        print("source", hashlib.sha256(proof.read_bytes()).hexdigest(), flush=True)
        check_proof(root, proof, label_set)
        print("accepted", len(KERNEL_MUTANTS), "negative theorems and entire")
        print("executable rejections", 486, "word mutations and 14 hint removals")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--emit", type=Path, help="write generated proof for inspection")
    args = cli.parse_args()
    if args.emit:
        with args.emit.open("x") as out:
            out.write(source())
    else:
        prove()
