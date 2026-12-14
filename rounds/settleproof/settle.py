"""Generate the proof input from the retained Billing class."""

import argparse
import gzip
import hashlib
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RATES = HERE.parent / "regions" / "linerates"
sys.path.insert(1, str(HERE.parent / "stakeproof"))
import bind as previous

# isort: split
from capture_class import digest
from dynamic_window import deref, from_row, register, require
from verify_dynamic import LIBRARY, check_proof, constant_term

EVIDENCE = "ed41e9dc09e3d9316b6287ca3e4528a852585294094c4e4aa0ed9a01ebd28352"
PIN = "1e933725025334772269118f695d0718a5bc0046"
PINS = {6: 573, 9: 980, 11: 1385, 14: 1402, 15: 1407, 16: 1412, 17: 1417, 18: 1422}


def data():
    record = json.loads(gzip.decompress((RATES / "billing.json.gz").read_bytes()))
    require(record["version"]["commit"] == PIN, "wrong compiler")
    result = record["result"]
    require(digest(result) == EVIDENCE, "wrong class")
    return result


def capture():
    d = data()
    artifact = d["class"]
    words = [int(w, 16) for w in artifact["bytecode"]]
    hints = artifact["hints"]
    require(d["entry"] == 1 and d["functions"][1][2] == 161, "caller")
    calls = [c for c in d["calls"] if c[3] == 9]
    require([pc for _, pc, end, dest in calls] == [226, 1164, 1192], "missing calls")
    for _, pc, end, _ in calls:
        require(
            end == pc + 2
            and words[pc] == 0x1104800180018000
            and (pc + words[pc + 1]) % previous.P == 980,
            "dispatch",
        )
    segments = {}
    covered = set()
    for i, start in PINS.items():
        require(d["functions"][i][2] == start, "wrong segment")
        size = artifact["bytecode_segment_lengths"][i]
        segments[start] = words[start : start + size]
        covered.update(range(start, start + size))
    require(len(covered) == 305, "scope")
    dynamic = {}
    fixed = {}
    for row in d["rows"]:
        pc = row["pc"]
        require(pc in covered, "outside loop")
        if row["refs"][2].isdecimal():
            fixed[pc] = constant_term(row, words, hints)
        else:
            dynamic[pc] = from_row(row, words, hints)
    require(len(dynamic) == 3 and len(fixed) == 2, "division sites")
    selected = {}
    for pc, items in hints:
        if pc not in covered:
            continue
        [record] = items
        [op] = record
        h = record[op]
        require(pc not in selected, "duplicate hint")
        if pc in fixed:
            selected[pc] = f".fixed ({fixed[pc]})"
        elif op == "TestLessThanOrEqual" and set(h["rhs"]) == {"Deref"}:
            require(set(h) == {"lhs", "rhs", "dst"}, "gas hint shape")
            selected[pc] = (
                f".lowerBound {previous.immediate(h['lhs'])} {deref(h['rhs']).lean()} {register(h['dst']).lean()}"
            )
        else:
            selected[pc] = previous.recipe(pc, record, dynamic)
    require((dynamic.keys() | fixed.keys()) <= selected.keys(), "missing division hint")
    return segments, selected


def module():
    segments, hints = capture()
    chunks = previous.render(f"⟨{p},{previous.render(v)}⟩" for p, v in segments.items())
    sites = previous.render(f"({p},{r})" for p, r in hints.items())
    return f"""import Changes
open Settle
set_option maxRecDepth 8000
set_option maxHeartbeats 3000000
def actual : Image := ⟨{chunks},{sites}⟩
def script := walk actual 150 initial
"""


# Adversarial edits make a call repeat the prior row, change a
# denominator, skip an error, or silently credit the wrong balance.
KERNEL_MUTANTS = {
    "gasThreshold": (988, 0),
    "readTotal": (995, 32),
    "chargeNumerator": (1032, 16),
    "chargeCheck": (1065, 32),
    "weakContradiction": (1064, 0),
    "refundHigh": (1104, 0),
    "chargeCap": (1097, 0),
    "fixedDenominator": (1132, 0),
    "recombine": (1136, 32),
    "borrow": (1150, 0),
    "skipRow": (1160, 2),
    "recursiveTarget": (1165, 0),
    "nakedReturn": (1166, 32),
    "dropLow": (1189, 32),
    "creditBorrow": (1191, 0),
    "finalGas": (1226, 0),
    "panicPayload": (1413, 0),
}
DECLARATIONS = """
theorem entire : Settle.Certified actual :=
  Settle.certify _ (by decide +kernel) (by decide +kernel) (by decide +kernel)
#print axioms entire

-- These executable checks never supply facts to the kernel theorem.
#eval show IO Unit from do
  unless corresponds actual do throw (IO.userError "positive failed")
  unless (trials actual).length = 610 do throw (IO.userError "coverage")
  let (words,hints) := escaped actual
  unless words.isEmpty && hints.isEmpty do throw (IO.userError "accepted mutation")
"""


def source():
    out = module() + DECLARATIONS
    for name, (pc, bit) in KERNEL_MUTANTS.items():
        out += f"""
theorem {name} : corresponds (change actual {pc} {bit}) = false := by decide +kernel
#print axioms {name}
"""
    return out


def foundation(root):
    domain = root / "Domain.lean"
    domain.write_text("\n".join((HERE.parent / p).read_text() for p in LIBRARY))
    check_proof(root, domain, set())
    folders = (
        (
            "divisioncheck",
            "Dynamic",
            {
                "Facts": "all honest",
                "Decode": "interpret checks fresh",
                "Typed": "typed certify",
                "Stake": "Stake.power Stake.split_exact",
            },
        ),
        (
            "regions/commission",
            "Ratio",
            {"Ratio": "checked downcast specification fused single"},
        ),
        (
            "ratiocheck",
            "Slots",
            {
                "Slots": "division product direct increment dual correct complete",
                "Kernel": "Kernel.certify",
            },
        ),
        (
            "stakeproof",
            "Weight",
            {
                "Spec": "summarize",
                "Walk": "",
                "Math": "term verified limitChecks",
                "Sound": "lower_division all_covered",
            },
        ),
        (
            "settleproof",
            "Settle",
            {
                "Terms": "",
                "Machine": "",
                "Billing": "",
                "Debit": "pay_correct rebate_correct",
                "Charge": "verified",
                "Progress": "",
                "Loop": "exact_result metered",
                "Policy": "projection",
                "Cover": "all_covered",
                "Settlement": "certify",
                "Changes": "",
            },
        ),
    )
    for folder, prefix, files in folders:
        for name, labels in files.items():
            checked = {prefix + "." + v for v in labels.split()}
            check_proof(root, HERE.parent / folder / (name + ".lean"), checked)


def prove():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        proof = root / "Function.lean"
        proof.write_text(source())
        print("source", hashlib.sha256(proof.read_bytes()).hexdigest(), flush=True)
        foundation(root)
        check_proof(root, proof, {"entire"} | KERNEL_MUTANTS.keys())
        print("accepted", len(KERNEL_MUTANTS), "negative theorems and entire")
        print("executable rejections", 610, "word mutations and 13 hint removals")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--emit", type=Path, help="write generated proof for inspection")
    args = cli.parse_args()
    if args.emit:
        with args.emit.open("x") as out:
            out.write(source())
    else:
        prove()
