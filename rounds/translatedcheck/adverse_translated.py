"""Change well-typed Sierra inputs, checked labels and packed results, preserving the ABI."""

import argparse
import json
import re
from copy import deepcopy
from pathlib import Path

from laws import CASES, HERE, TYPES
from run_translated import SUITE

# isort: split
from compare_user import batch, execute, responses
from compiled_pair import image
from layouts import bounds, ensure
from linear_sierra import Linear, render
from proofs import check_lines


def mutation(ty, src):
    first, second = [str(int.from_bytes(x, "big")) for x in (b"first", b"second")]
    ensure(src.count(first) == src.count(second) == 1, "ambiguous label")
    src = src.replace(first, "TEMP").replace(second, first).replace("TEMP", second)
    ops = dict(re.findall(r"^libfunc \[(\d+)\] = (.*);", src, re.MULTILINE))
    cmp = ty + ("_diff" if ty.startswith("i") else "_overflowing_sub")
    lines = src.splitlines(keepends=True)
    planned = {}
    for i, line in enumerate(lines):
        if m := re.fullmatch(r"F(\d+):\n", line):
            fn = int(m[1])
            name = list(CASES)[fn] if fn < len(CASES) else None
        if not (m := re.match(r"^\[(\d+)\]\((.*?)\)", line)):
            continue
        op = ops[m[1]]
        args = m[2].split(", ")
        if (
            name == "gross" and op.startswith("struct_construct<") and len(args) == 2
        ) or (name in ("wrapped", "lost", "opposite") and op == cmp and len(args) == 3):
            a, b = m.span(2)
            edit = [*args[:-2], args[-1], args[-2]]
            # In each changed guard take the final raw comparison.
            planned[name] = (i, line[:a] + ", ".join(edit) + line[b:])
    ensure(set(planned) == {"gross", "wrapped", "lost", "opposite"}, "mutation site")
    for pos, new in planned.values():
        lines[pos] = new
    return "".join(lines)


def attack(data, runner):
    d = deepcopy(data)
    modules = ["checks_" + t for t in TYPES]
    d["inputs"] = {k: d["inputs"][k] for k in modules}
    vectors = []
    proofs = [(HERE / "Arithmetic.lean").read_text()]
    targets = {"Arithmetic.near", "Arithmetic.modulo"}
    for module, t in zip(modules, TYPES, strict=True):
        lo, hi = bounds(t)
        raw = d["programs"]["B"][module]
        original = Linear(image(d, "B", module), t)
        raw["sierra"] = mutation(t, raw["sierra"])
        altered = Linear(image(d, "B", module), t)
        for name, args in {
            "gross": [0, 1, 0, 0],
            "tagged": [hi, 0, 1, 0],
            "wrapped": [hi, 0, 1, 0],
            "lost": [1, 0, 0, 2],
            "opposite": [1, 2, 2, 0],
        }.items():
            fn = f"{name}_{t}"
            vectors.append({"module": module, "method": fn, "id": fn, "args": args})
            label = f"{module}::{module}::{fn}"
            before, after = [
                render(t, g.root(label, "abcd"))[0] for g in (original, altered)
            ]
            a, b, c, e = args
            theorem = "changed_" + fn
            proofs.append(f"""theorem {theorem} :
                let a : Int := {a}
                let b : Int := {b}
                let c : Int := {c}
                let d : Int := {e}
                let lo : Int := {lo}
                let hi : Int := {hi}
                lo ≤ a ∧ a ≤ hi ∧ lo ≤ b ∧ b ≤ hi ∧ lo ≤ c ∧ c ≤ hi ∧ lo ≤ d ∧ d ≤ hi ∧
                ({before} : Arithmetic.Value) ≠ {after} := by decide +kernel
#print axioms {theorem}""")
            targets.add(theorem)
    check_lines("\n".join(proofs), targets)
    print(len(vectors), "distinct symbolic counterexamples")
    if not runner:
        return
    info = json.loads((runner / "receipt.json").read_text())
    vm = execute(d, vectors, runner / "runner", info)
    for module, calls in batch(d, vectors):
        rows = {k: vm["runs"][k][module].splitlines() for k in "AB"}
        for i, (job, budget, forms) in enumerate(calls):
            x, y = [responses(forms[k][0], budget, rows[k][i], i)[0] for k in "AB"]
            ensure(x != y, "accepted edit " + job["id"])
    print(len(vectors), "VM discrepancies")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--runner-dir", type=Path)
    args = cli.parse_args()
    attack(SUITE.read(), args.runner_dir.resolve() if args.runner_dir else None)
