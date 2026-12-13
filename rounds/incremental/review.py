"""Cross-check the local supplementary receipts against the reviewed compiler pair."""
import hashlib
import json
from pathlib import Path
import tempfile
from statistics import median

from check import CONFIG, HERE, digest, inputs, run
from reduction import proof
from translate import source, theorem
from scale import PERIODS, generate


def load(name):
    return json.loads((HERE / (name + ".json")).read_text())


def rows(data, reference):
    if data["machine"] != reference["machine"]:
        raise ValueError("Machine changed")
    for name in ("A", "B"):
        actual = data["revisions"][name]
        expected = reference["revisions"][name]
        for field in ("tree", "commit", "cargo_lock"):
            if actual[field] != expected[field]:
                raise ValueError(f"{field} changed")
        for key in ("cairo-test", "cairo-compile", "sierra-compile", "ls_reexec"):
            if actual["executables"][key] != expected["executables"][key]:
                raise ValueError(f"{key} changed")
    samples = data["samples"]
    if "".join(row["arm"] for row in samples) != CONFIG["order"]:
        raise ValueError("Incorrect order")
    for a, b in [(0, 3), (1, 2)]:
        if samples[a]["vm"] != samples[b]["vm"]:
            raise ValueError("Unstable counters")
    for key in sorted(set().union(*(row["vm"] for row in samples))):
        print(key, *(row["vm"].get(key, 0) for row in samples))
    return samples


def replay(supplement, scale, reduction):
    """Recheck universal theorems on the retained instructions without a compiler checkout."""
    if reduction["checker"] != digest(HERE / "reduction.py"):
        raise ValueError("Reduction checker changed")
    if reduction["revision"] != scale["revisions"]["B"] or reduction["machine"] != scale["machine"]:
        raise ValueError("Reduction build changed")
    exported = generate(1).split("#[test]")[0].replace("fn reduce", "pub fn reduce")
    if hashlib.sha256(exported.encode()).hexdigest() != reduction["source"]:
        raise ValueError("Reduction input changed")
    text = proof(reduction["instructions"])
    if hashlib.sha256(text.encode()).hexdigest() != reduction["theorem"]:
        raise ValueError("Reduction theorem changed")
    scalar = (HERE / "Optimizer.lean").read_text() + "\nopen ScalarCASM\n"
    widths = (8, 16, 32, 64)
    cases = [(a, b, "*+") for a in widths for b in widths if a <= b]
    cases.extend((16, 32, ops) for ops in ("++", "+*", "**", "*+*", "+*+"))
    programs = supplement["proof"]["programs"]
    if len(programs) != len(cases):
        raise ValueError("Incomplete program set")
    for i, ((src, dst, ops), program) in enumerate(zip(cases, programs)):
        if source(src, dst, ops) != program["source"] or len(program["instructions"]) != len(ops) + 3:
            raise ValueError("Scalar case changed")
        scalar += theorem(i, src, dst, ops, program["instructions"])
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "Replay.lean"
        for code, expected in [(text, reduction["axioms"]), (scalar, supplement["proof"]["axioms"])]:
            path.write_text(code)
            if run("lean", "-DwarningAsError=true", path) != expected or "sorryAx" in expected:
                raise ValueError("Lean dependencies changed")


def main():
    reference = load("one")
    supplement, scale = load("supplement"), load("scale")
    if inputs() != supplement["inputs"]:
        raise ValueError("Supplement sources changed")
    if scale["model"] != digest(HERE / "Sharing.lean"):
        raise ValueError("Sharing model changed")
    if scale["generator"] != digest(HERE / "scale.py") or scale["source"] != hashlib.sha256(
        "".join(map(generate, PERIODS)).encode()
    ).hexdigest():
        raise ValueError("Scaling fixture changed")
    replay(supplement, scale, load("reduction"))
    print("metric A B B A")
    samples = rows(supplement, reference)
    for path in ("contracts/hello_starknet.cairo", "utils.cairo"):
        times = [sorted(s["edit_ns"][path]) for s in samples]
        if any(len(t) != 64 or min(t) <= 0 for t in times):
            raise ValueError("Missing measurements")
        print(path, "median ms", *(round(median(t) / 1e6, 3) for t in times))
        print(path, "p95 ms", *(round(t[60] / 1e6, 3) for t in times))
    rows(scale, reference)


if __name__ == "__main__":
    main()
