"""Translate two actual fork outputs and have Lean check the complete instruction text."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from measure import HERE, WORK, ENV, digest, revision


def decode(line):
    if line == "[ap + 0] = 0, ap++;":
        return ".zero"
    match = re.fullmatch(r"\[ap \+ 0\] = \[([af])p \+ -([1-9])\], ap\+\+;", line)
    if match:
        n = int(match[2])
        if match[1] == "a":
            return f".back {n-1}"
        if n in (4, 5, 6):
            return f".frame {n}"
    match = re.fullmatch(r"\[ap \+ 0\] = \[fp \+ -([456])\] \* \[fp \+ -([456])\], ap\+\+;", line)
    if match:
        return f".product {match[1]} {match[2]}"
    raise ValueError("Unsupported instruction")


def encode(name, lines):
    if not re.fullmatch(r"jmp rel [0-9]+ if \[fp \+ -3\] != 0;", lines[0]):
        raise ValueError("Missing boolean selector")
    split = lines.index("ret;")
    if lines[-1] != "ret;" or lines.count("ret;") != 2:
        raise ValueError("Missing return")
    arms = [", ".join(map(decode, part)) for part in (lines[1:split], lines[split+1:-1])]
    return f"""
def {name} : Code := ⟨[{arms[0]}], [{arms[1]}]⟩
example : assembly {name} = {json.dumps(lines)} := by decide
"""


def proof(programs):
    prelude = "\n".join((HERE / name).read_text() for name in ("Flow.lean", "Branches.lean"))
    return prelude + "\nopen Branches Flow\n" + "".join(
        encode(name, programs[name]) for name in ("amount", "quote")
    ) + """
theorem emitted_amount (small : Bool) (x : Fin 256) (y : Fin 65536) (other : Nat) :
    run amount small (fun i => if i = 5 then x.val else if i = 4 then y.val else other) =
      (checked (2^32) (if small then x.val else y.val)).map (fun v => [v, 0, 0]) := by
  have fitsX : x.val < 2^32 := by omega
  have fitsY : y.val < 2^32 := by omega
  cases small <;> simp [checked, fitsX, fitsY] <;> rfl

theorem emitted_quote (domestic : Bool) (a b qty : Fin Flow.p) :
    run quote domestic (fun i => if i = 6 then a.val else if i = 5 then b.val else qty.val) =
    (let rate := if domestic then a.val else b.val
     let value := if domestic then (a.val * qty.val) % Flow.p else (qty.val * b.val) % Flow.p
     some [(qty.val * rate) % Flow.p, value, value]) := by
  cases domestic
  · rfl
  · change some [a.val * qty.val % Flow.p, a.val * qty.val % Flow.p, a.val * qty.val % Flow.p] =
      some [qty.val * a.val % Flow.p, a.val * qty.val % Flow.p, a.val * qty.val % Flow.p]
    rw [Nat.mul_comm qty.val a.val]

#print axioms emitted_amount
#print axioms emitted_quote
"""


def check(programs, directory):
    path = directory / "Emitted.lean"
    path.write_text(proof(programs))
    return subprocess.run(["lean", "-DwarningAsError=true", path], text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--candidate", default="candidate")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        tmp = Path(directory)
        tree = WORK / args.candidate
        if args.replay:
            receipt = json.loads(args.output.read_text())
            programs = receipt["programs"]
        else:
            text = (HERE / "fees.cairo").read_text()
            programs = {}
            tools = tree / "target/release"
            for key, name in [("amount", "decode"), ("quote", "quote")]:
                start = text.index("pub fn " + name + "(")
                src, si, ca = [tmp / (name + "." + ext) for ext in ("cairo", "sierra", "casm")]
                src.write_text(text[start:text.index("\n}", start)+2] + "\n")
                subprocess.run([tools/"cairo-compile", "-s", src, si], cwd=tree, env=ENV, check=True)
                subprocess.run([tools/"sierra-compile", si, ca], cwd=tree, env=ENV, check=True)
                programs[key] = ca.read_text().splitlines()
        outcome = check(programs, tmp)
        if outcome.returncode or "sorryAx" in outcome.stdout:
            raise ValueError(outcome.stdout[:1400])
        theorem = digest(tmp / "Emitted.lean")
        for old, new in [("rel 8", "rel 7"), ("[fp + -5]", "[fp + -4]")]:
            bad = dict(programs, amount=[line.replace(old, new) for line in programs["amount"]])
            rejected = check(bad, tmp)
            if not rejected.returncode or "error" not in rejected.stdout:
                raise ValueError("Accepted mutation")
        if args.replay:
            if theorem != receipt["theorem"] or outcome.stdout != receipt["proof"]:
                raise ValueError("Evidence changed")
        else:
            with args.output.open("x") as out:
                json.dump(dict(programs=programs, compiler=revision(tree), theorem=theorem,
                               proof=outcome.stdout, source=digest(HERE/"fees.cairo")), out, indent=2)
                out.write("\n")
        print(outcome.stdout)


if __name__ == "__main__":
    main()
