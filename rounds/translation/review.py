"""Check Sierra dataflow, hint metadata and Lean obligations over raw CASM words."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

import assembly
import capture
import sierra
from capture import COMMITS, HERE, WORK, digest

# Read the shared authority directly. No changes to the scoring infrastructure.
LIBRARY = ("../proof/Arithmetic.lean", "../proof/Product.lean", "../radix/Guarantee.lean",
           "../radix/Verifier.lean", "../validation/Translation.lean", "../division/Division.lean")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def hints(name, shared):
    family, _, d = sierra.shape(name)
    if family == "bits":
        return "[]"
    runtime = family == "runtime"
    q = 3 if runtime else 0

    def cell(register, offset):
        return "CellRef { register: " + register + ", offset: " + str(offset) + " }"

    x = "Deref(" + cell("FP", -4 if runtime else -3) + ")"
    y = ("Deref(" + cell("FP", -3) + ")" if runtime else
         "Immediate(BigIntAsHex { value: " + str(d) + " })")
    record = ("Core(Core(DivMod { lhs: " + x + ", rhs: " + y + ", quotient: " +
              cell("AP", q) + ", remainder: " + cell("AP", q+1) + " }))")
    return "[" + ", ".join(f"({pc}, [{record}])" for pc in ([0] if shared else [0, 8])) + "]"


def metadata(name, shared, record):
    require(set(record) == {"words", "casm", "hints", "sierra"}, "bad record shape")
    require(record["hints"] == hints(name, shared), "unexpected hints")
    words = record["words"]
    require(0 < len(words) <= 32 and all(type(w) is int and 0 <= w < 2**252 for w in words),
            "invalid word")
    assembly.check(record["casm"], words, name, shared)
    return sierra.replay(record["sierra"], name, shared)


def reject_mutations(name, shared, record):
    # Mutate actual Sierra values, preserving the arity and type of every return component.
    text = record["sierra"]
    shape = sierra.shape(name)[0]
    arity = 3 if shape == "bits" else 2
    [lib] = re.findall(r"libfunc (\[\d+\]) = struct_construct<[^;]+>;",
                       text)[:1]
    rx = re.compile(r"^\[\d+\]\(((?:\[\d+\], ){%d}\[\d+\])\) -> \(\[\d+\]\);$" %
                    (arity - 1), re.M)
    [result] = list(rx.finditer(text))
    require(result.group().startswith(lib + "("), "unexpected result constructor")
    args = result[1].split(", ")
    flipped = text[:result.start(1)] + ", ".join(reversed(args)) + text[result.end(1):]
    duplicate = text[:result.start(1)] + ", ".join([args[0]]*arity) + text[result.end(1):]
    mutations = [dict(record, sierra=flipped), dict(record, sierra=duplicate)]
    mutations.append(dict(record, casm=record["casm"].replace(", ap++;", ";", 1)))
    if shape == "bits":
        mutations.append(dict(record, hints="[(0, [])]"))
    else:
        mutations.append(dict(record, hints=record["hints"].replace("AP", "FP", 1)))
        mutations.append(dict(record, hints="[]"))
    for mutant in mutations:
        try:
            metadata(name, shared, mutant)
        except ValueError:
            pass
        else:
            raise ValueError(f"Accepted changed output order, ownership or hint in {name}")
    return len(mutations)


def proof(name, shared, words, suffix):
    family, _, d = sierra.shape(name)
    selected = str(shared).lower()
    flag = str(family == "runtime").lower()
    code = f"code_{suffix}"
    source = [f"def {code} : List Nat := {words}"]
    if family == "bits":
        spec = f"ValidBits {selected} {code}"
        certify = f"bit_certificate {selected} {code} (by decide +kernel)"
        wrong = "bitwise {} ≠ some (bitPattern " + selected + ")"
    else:
        spec = f"ValidFixed {selected} {code} {d}" if d else f"ValidRuntime {selected} {code}"
        prefix = f"typed_{family} {selected} {code}"
        certify = (f"{prefix} {d} (by decide +kernel) (by decide +kernel)" if d else
                   f"{prefix} (by decide +kernel)")
        wrong = f"division {flag} {selected} {{}} ≠ some (divPattern {flag} {selected} {d or 0})"
    source.append(f"theorem certified_{suffix} : {spec} := {certify}")
    source.append(f"#print axioms certified_{suffix}")
    edits = []
    # Flip a low bit of every word (immediates included), as well as the
    # opcode extension on every instruction. Drop/append a word at return.
    for i, value in enumerate(words):
        for bit in (0, 63):
            mutated = words.copy()
            mutated[i] = value ^ (1 << bit)
            edits.append(mutated)
    edits.extend([words[:-1], words + [words[-1]]])
    # Redirect first and last returned values while preserving instruction flags.
    swapped = words.copy()
    if family == "bits":
        swapped[-4], swapped[-2] = swapped[-2], swapped[-4]
    else:
        # Copy instructions are based on AP at their own execution point.
        swapped[-3], swapped[-2] = swapped[-2] + 2**32, swapped[-3] - 2**32
    edits.append(swapped)
    for mutant in edits:
        source.append("example : " + wrong.format(mutant) + " := by decide +kernel")
    return source, len(edits)


def generate(data):
    require(data["cases"] == capture.sources(), "source mismatch")
    require(data["source"] == {file:digest(HERE/file) for file in ("assemble.rs","capture.py")},
            "changed capture code")
    require(set(data["programs"]) == set(COMMITS), "compiler pair mismatch")
    hashes = {}
    results = {}
    lines = [(HERE/path).read_text() for path in LIBRARY + ("Functions.lean",)]
    lines += ["namespace Checked.Outputs", "set_option maxHeartbeats 2000000"]
    counter = Counter()
    for name, commit in COMMITS.items():
        require(data["revisions"][name]["commit"] == commit, "commit mismatch")
        shared = name == "outputs"
        arm = "B" if shared else "A"
        group = data["programs"][name]
        require(set(group) == set(data["cases"]), "missing programs")
        hashes[arm] = hashlib.sha256(json.dumps(group, sort_keys=True).encode()).hexdigest()
        entries = {}
        counts = Counter()
        for case, record in sorted(group.items()):
            family, _, d = sierra.shape(case)
            counts["functions"] += 1
            counts[family] += metadata(case, shared, record)
            counter["negative_metadata"] += reject_mutations(case, shared, record)
            words = record["words"]
            counts["words"] += len(words)
            signature = (family, d)
            if signature in entries:
                require(entries[signature] == words, "unexpected encoding divergence")
            else:
                entries[signature] = words
                fragment, n = proof(case, shared, words, f"{arm}_{case}")
                lines.extend(fragment)
                counter["negative_bytecode"] += n
        counts["distinct_images"] = len(entries)
        require(len({tuple(w) for w in entries.values()}) == len(entries), "shape aliasing")
        results[name] = dict(counts)
    require(data["samples"] == [dict(arm=arm, sha256=hashes[arm]) for arm in "ABBA"],
            "mismatched paired samples")
    lines.append("end Checked.Outputs")
    return "\n".join(lines)+"\n", dict(counts=results, checks=dict(counter))


def review(data):
    source, report = generate(data)
    with tempfile.TemporaryDirectory(dir=WORK/"translationrun") as tmp:
        p = Path(tmp)/"Verify.lean"
        p.write_text(source)
        run = subprocess.run(["lean", "-j2", "-M2600", "-DwarningAsError=true", p],
                             capture_output=True, text=True, timeout=300)
        if run.returncode:
            raise RuntimeError(run.stdout[-3000:] + run.stderr[-1500:])
        jobs = [s for s in run.stdout.splitlines() if s.startswith("'Checked.Outputs.certified_")]
        require(len(jobs) == 10 and "sorryAx" not in run.stdout, "incomplete proof")
    report["proof_sha256"] = hashlib.sha256(source.encode()).hexdigest()
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--rebuild", action="store_true")
    args = parser.parse_args()
    (WORK/"translationrun").mkdir(parents=True,exist_ok=True)
    data = json.loads((HERE/"receipt.json").read_text())
    if args.rebuild:
        with tempfile.TemporaryDirectory(dir=WORK/"translationrun") as tmp:
            fresh = capture.capture(Path(tmp))
        require(data == fresh, "rebuild differs from retained evidence")
    print(json.dumps(review(data), indent=2, sort_keys=True))
