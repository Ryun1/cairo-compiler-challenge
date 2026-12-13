"""Decode emitted guarded arithmetic and check the resulting trees against source specifications."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from decode import Decoder
from partition import ENV, HERE, PROGRAMS, WORK, digest, fixture, revision

MAX = 2**128-1
# Independent source specifications. The disjunction at 99 is intentional.
SPECS = {
    "shift": (255, "if x < 100 then x+100 else x-100"),
    "mirror": (255, "if 99 < x then x-100 else x+100"),
    "merged": (2**32-1, "if x < 10 then x+48 else x-10"),
    "ceiling": (MAX, f"if {MAX-1} < x then x-123 else x+1"),
    "nested": (255, "if x < 10 then 0 else if x < 20 then x+230 else 1"),
    "guarded": (255, "if x < 10 then x+48 else if x < 36 then x+87 else 0"),
}
LEAN = ("../induction/Guard.lean","Partition.lean","Demand.lean")


def theorem(name,tree):
    limit,spec = SPECS[name]
    # For merged the decoder checks the exact two-input prologue before the
    # decision. Prove the larger domain 0..999, covering x or literal 999.
    hi = 999 if name=="merged" else limit
    return f"""
theorem valid_{name} (x y : Nat) (hx : x ≤ {hi}) :
    (accepts x y {tree} ↔ y = ({spec})) ∧ accepts x ({spec}) {tree} := by
  have ok : safe {limit} 0 {hi} {tree} := by simp [safe]
  have eq : run x {tree} = ({spec}) := by
    simp only [run]
    repeat' split
    all_goals omega
  have total := exists_tree {tree} {limit} 0 {hi} x ⟨by omega,hx⟩ (by decide) (by decide) ok
  have unique (z : Nat) := exact_tree {tree} {limit} 0 {hi} x z ⟨by omega,hx⟩
    (by decide) (by decide) ok
  rw [eq] at total
  exact ⟨⟨fun h => ((unique y).mp h).1.trans eq, fun h => h.symm ▸ total⟩, total⟩
#print axioms valid_{name}
"""


def check(programs):
    def decode(name, lines):
        return Decoder(lines,name=="merged").decode()
    trees = {n:decode(n,programs[n]) for n in SPECS}
    prefix = "\n".join((HERE/name).read_text() for name in LEAN)+"\nopen Partition\n"
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp)/"Verify.lean"
        def run(cases):
            file.write_text(prefix+"".join(theorem(n,t) for n,t in cases.items()))
            return subprocess.run(["lean","-DwarningAsError=true",file],
                                  text=True,capture_output=True,timeout=90)
        proof = run(trees)
        if proof.returncode or "sorryAx" in proof.stdout or any(
                f"'valid_{n}'" not in proof.stdout for n in SPECS):
            raise ValueError(proof.stdout[:3400]+proof.stderr)
        # Corrupt layout or the correspondence between a hint and its check.
        for name,idx,old,new in [
                ("shift",0,"-100","-101"), ("mirror",4,"rel 14","rel 15"),
                ("nested",10,"+ 1]","+ 0]"), ("merged",14,"-6","-5"),
                ("guarded",11,"-3","-2"), ("ceiling",8,"= 0","= 1")]:
            lines = programs[name].copy()
            if old not in lines[idx]:
                raise ValueError("Ineffective mutation "+name+" "+lines[idx])
            lines[idx] = lines[idx].replace(old,new)
            try:
                decode(name,lines)
            except ValueError:
                continue
            raise ValueError("Decoder accepted damaged instruction")
        # Well-formed code that computes a different value must fail in Lean.
        for name,idx,old,new in [("shift",10,"+ 100","+ 99"),
                                 ("guarded",24,"+ 97","+ 96"),
                                 ("ceiling",15,"+ 123","+ 122")]:
            lines = programs[name].copy()
            lines[idx] = lines[idx].replace(old,new)
            bad_tree = decode(name,lines)
            if bad_tree==trees[name]:
                raise ValueError("Ineffective arithmetic mutation "+lines[idx])
            result = run({name:bad_tree})
            if result.returncode==0 or "omega" not in result.stdout:
                raise ValueError("Mutation was not rejected by arithmetic proof "+result.stdout[-700:])
    return {"trees":trees,"axioms":proof.stdout}


def inputs():
    sources = {name:digest(fixture(name)) for name in PROGRAMS}
    return dict(programs=sources,validator={n:digest(HERE/n) for n in (*LEAN,"validate.py","decode.py")})


def review(data):
    if data["sources"]!=inputs() or data["proof"]!=check(data["B"]):
        raise ValueError("Translation changed")
    for name in ("live","unused"):
        if data["A"][name]!=data["B"][name]:
            raise ValueError("Negative control changed")
    for name in PROGRAMS:
        print(name,*[len(data[arm][name]) for arm in "AB"])
    print(data["proof"]["trees"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    trees = dict(A=WORK/"induction",B=WORK/"partition")
    def pins():
        return {k:dict(**revision(t),tools={f:digest(t/"target/release"/f)
                     for f in ("cairo-compile","sierra-compile")}) for k,t in trees.items()}
    data = dict(revisions=pins(),sources=inputs(),A={},B={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        si,ca = Path(tmp)/"input.sierra",Path(tmp)/"output.casm"
        for arm,tree in trees.items():
            for name in PROGRAMS:
                tools = tree/"target/release"
                subprocess.run([tools/"cairo-compile","-s",fixture(name),si],
                               cwd=tree,env=ENV,check=True)
                subprocess.run([tools/"sierra-compile",si,ca],cwd=tree,check=True,
                               env=dict(ENV,PRINT_CASM_BYTECODE_OFFSETS="1"))
                data[arm][name] = ca.read_text().splitlines()
    if pins()!=data["revisions"]:
        raise ValueError("Unstable compiler")
    data["proof"] = check(data["B"])
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")


if __name__=="__main__":
    main()
