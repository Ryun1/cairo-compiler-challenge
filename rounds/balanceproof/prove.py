"""Run direct Lean proofs on every emitted balance split."""

import argparse
import hashlib
import sys
import tempfile
from pathlib import Path

from bind_image import PRE, block, control, require
from images import CAPTURE, PINS, load
from inputs import HERE, cases

sys.path.insert(1, str(HERE.parent / "divisioncheck"))
from verify_dynamic import check_proof

ARTIFACT = "67e2a56606626ef50dc833cca74f575a7b9291e1c7f75da7f06b9ed360ada5cf"
EXPECTED = {"zenith": 16, "balanceplan": 38, "balanceform": 48}
# Fixed PC edits exercise metadata and exits that a numerical comparison
# alone cannot check. Names are in the balanceform lane.
EDITS = {
    "rate_16": {"cost": (1, 0), "negative": (2, 32), "jump": (4, 0), "raise": (46, 0)},
    "double_123": {"checkedTail": (27, 16), "wrongRc": (35, 32), "ap": (37, 0)},
    "middle": {"skipBarrier": (27, 0), "checkpointPayload": (92, 0)},
    "observe": {"lostIntermediate": (60, 32)},
    "restore": {"addPanic": (99, 0), "borrowPanic": (104, 0)},
    "fork": {"opening": (0, 32), "weight": (10, 0), "secondWeight": (12, 0)},
    "double_122": {"maximum": (1, 0), "ceilGuard": (13, 0)},
}
REWRITES = {
    "rate_16": "[.mul (.arg 1) 15,.debit (.arg 0) (.prev 0)]",
    "alias_all": "[.mul (.arg 0) 15,.debit (.arg 0) (.prev 0),.debit (.prev 0) (.arg 0)]",
    "double_122": "[.mul (.arg 0) (2^122-1)]",
    "wide": "[.mul (.arg 0) (2^121),.mul (.arg 0) (2^121),.credit (.prev 1) (.prev 0)]",
    "alias_credit": "[.mul (.arg 0) 8,.mul (.arg 1) 17,.credit (.prev 1) (.prev 0)]",
}


def foundation(path):
    check_proof(
        path, HERE.parent / "sumproof/Casts.lean", {"Checked.Reduction.admissible"}
    )
    for stem, theorems in (
        ("Vector", "plus times"),
        ("Tape", "arithmetic"),
        ("Source", "precise"),
        ("Split", "behavior visible"),
        ("Shape", "certify"),
        ("Leading", "guarded_behavior joined_visible"),
        ("Fork", "certifyLead"),
        ("Control", "Control.exact Control.visible"),
        ("Branches", "Control.certify"),
        ("Faults", "ceiling noLift beyond"),
    ):
        check_proof(
            path, HERE / (stem + ".lean"), {"Ledger." + s for s in theorems.split()}
        )


def bundle(tree, rows):
    from machine import hints

    groups = {c.name: c for c in cases()}
    out = [PRE]
    labels = set()
    words = 0
    records = 0
    checked = set()
    for name, row in rows.items():
        if "DivMod" not in row["hints"]:
            continue
        checked.add(name)
        if name in groups:
            case = groups[name]
            body = block(case, row)
            test = (
                "leading img source ops"
                if name == "fork"
                else f"check img source {str(case.post).lower()} ops"
            )
        else:
            require(name in {"middle", "observe", "restore"}, "unknown control")
            body = control(name, row)
            test = f"Control.check img .{name}"
        labels.add(name + ".entire")
        words += len(row["words"])
        records += len(hints(row["hints"]))
        out.extend(
            [
                f"namespace {name}",
                body,
                f"""
def accept (img : Image) : Bool := {test}
#eval show IO Unit from do
  unless audit actual accept do throw (IO.userError "mutation escaped in {name}")
""",
            ]
        )
        if tree == "balanceform":
            for label, (pc, bit) in EDITS.get(name, {}).items():
                labels.add(name + "." + label)
                out.append(f"""theorem {label} : accept (change actual {pc} {bit})=false := by decide +kernel
#print axioms {label}""")
            if name in REWRITES:
                labels.add(name + ".incorrectWeights")
                out.append(f"""def bad : List Op := {REWRITES[name]}
def replaced := reemit actual.arity source false bad
-- Addressing and all bytecode including the suffix are valid.
theorem incorrectWeights : safe actual.arity bad 0 ∧
    coeffs bad [] ≠ source.vec ∧ check replaced source false bad=false := by decide +kernel
#print axioms incorrectWeights""")
        out.append(f"end {name}\n")
    require(len(checked) == EXPECTED[tree], "missing certified functions")
    print(
        tree,
        len(checked),
        "functions",
        words,
        "words",
        records,
        "hints",
        len(labels) - len(checked),
        "negative theorems",
        flush=True,
    )
    return "\n".join(out), labels, checked


def run(emit):
    require(
        hashlib.sha256(CAPTURE.read_bytes()).hexdigest() == ARTIFACT, "wrong capture"
    )
    data = load()
    if emit:
        emit.mkdir()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        if not emit:
            foundation(root)
        prior = None
        for tree in PINS:
            rows = data["runs"][tree]
            text, labels, checked = bundle(tree, rows)
            if prior:
                for name, row in rows.items():
                    if name not in checked:
                        for key in ("words", "hints"):
                            require(
                                prior[name][key] == row[key],
                                "changed uncertified function",
                            )
            prior = rows
            path = (emit or root) / (tree + ".lean")
            path.write_text(text)
            if not emit:
                check_proof(root, path, labels)
        print("written" if emit else "accepted")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--emit", type=Path, help="emit generated modules instead of checking"
    )
    run(cli.parse_args().emit)
