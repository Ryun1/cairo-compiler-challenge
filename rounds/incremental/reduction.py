"""Check the exported period-one function against the expanded reduction for all inputs."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from check import HERE, WORK, build, digest, host, run
from scale import generate
from translate import decode


def proof(lines):
    # The exported two-argument ABI has x and y at fp[-4] and fp[-3].
    # Give x+1 its own semantics. Decode all remaining instructions with the
    # scalar interpreter and disallow a third argument.
    head = "[ap + 0] = [fp + -4] + 1, ap++;"
    if lines[0] != head or any("[fp + -5]" in line for line in lines):
        raise ValueError("Wrong reduction entry")
    tail = ", ".join(map(decode, lines[1:]))
    prefix = (HERE / "Optimizer.lean").read_text()
    sharing = (HERE / "Sharing.lean").read_text().removeprefix("import Std")
    return prefix + "\n" + sharing + f"""
open ScalarCASM VerifiedScalar Reduction

def tailCode : List Instr := [{tail}]
example : "{head}" :: tailCode.map render = {json.dumps(lines)} := by decide

def plus (a b : Nat) := (a + b) % prime
def times (a b : Nat) := (a * b) % prime
def levels := [plus, times, plus, times, plus, times, plus, times, plus, times, plus]

-- First push the result of the immediate add. Use the last cell as the output.
-- Account for every other push with one binary operation per cell.
theorem emitted_reduction (x y : Fin prime) :
    (ScalarCASM.run 0 x y tailCode [plus x 1]).map
      (fun stack => (stack.head?, stack.length)) =
    some (some (tree (times (plus x 1) y, 2) levels).1, 13) := by
  rw [← preservation]
  rfl
#print axioms emitted_reduction
"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Choose a fresh file")
    tools, revision = build(WORK / "candidate", False)
    scale = json.loads((args.output.parent / "scale.json").read_text())
    if revision != scale["revisions"]["B"] or digest(HERE / "scale.py") != scale["generator"]:
        raise ValueError("Use the measured build and generator")
    with tempfile.TemporaryDirectory(dir=WORK) as scratch:
        src, si, ca, lean = [Path(scratch) / ("Reduction." + ext)
                             for ext in ("cairo", "sierra", "casm", "lean")]
        src.write_text(generate(1).split("#[test]")[0].replace("fn reduce", "pub fn reduce"))
        run(tools["cairo-compile"], "-s", src, si)
        run(tools["sierra-compile"], si, ca)
        lines = ca.read_text().splitlines()
        lean.write_text(proof(lines))
        try:
            axioms = run("lean", "-DwarningAsError=true", lean)
        except subprocess.CalledProcessError as err:
            raise ValueError(err.output[:1400]) from err
        if "sorryAx" in axioms or "emitted_reduction" not in axioms:
            raise ValueError("Incomplete reduction proof")
        result = dict(axioms=axioms, source=digest(src), theorem=digest(lean), instructions=lines,
                      machine=host(), revision=revision, checker=digest(Path(__file__)))
        with args.output.open("x") as f:
            json.dump(result, f, indent=2, sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    main()
