"""Check exact guarded-step CASM against the two reviewed instruction templates."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

from bench import WORK, ENV, HERE, NAMES, digest, revision

# Manually specified bounds from the standalone Cairo functions.
CASES = {
    "step": ("up", 1000, 2**32 - 1),
    "boundary": ("up", 2**128 - 1, 2**128 - 1),
    "down": ("down", 1001, 2**32 - 1),
}
PROGRAMS = (*NAMES, "down")


def check(code):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"GuardCheck.lean"
        def run(program):
            text = (HERE/"Guard.lean").read_text()+"\nopen Guard\nset_option maxRecDepth 4096\n"
            for name, (d, bound, limit) in CASES.items():
                text += f"""
example : render .{d} {bound} = {json.dumps(program[name])} := by decide
theorem checked_{name} (x y : Nat) (h : x ≤ {limit}) :
    (∃ lt r, cert lt x {bound} r ∧ writes .{d} lt x y) ↔
    y = result .{d} x {bound} ∧ y ≤ {limit} :=
  one_step .{d} x {bound} {limit} y h (by decide) (by decide)
#print axioms checked_{name}
"""
            path.write_text(text)
            return subprocess.run(["lean","-DwarningAsError=true",path],
                                  text=True,capture_output=True,timeout=90)
        ok = run(code)
        if ok.returncode or "sorryAx" in ok.stdout or ok.stdout.count("depends on axioms") != 8:
            raise ValueError(ok.stdout[-2000:] + ok.stderr)
        for name, i, old, new in [
                ("step", 0, "-1000", "-999"), ("step", 1, "rel 7", "rel 8"),
                ("down", 5, "1001", "1000"), ("boundary", 6, "+ 0]", "+ 1]"),
                ("down", 10, "+ 1,", "+ 2,"), ("step", 14, "= 0,", "= 1,")]:
            lines = code[name].copy()
            if old not in lines[i]:
                raise ValueError("Ineffective mutation")
            lines[i] = lines[i].replace(old,new)
            bad = run({**code,name:lines})
            if bad.returncode == 0 or "decide" not in bad.stdout:
                raise ValueError(bad.stdout[-1200:])
        return ok.stdout


def inputs():
    files = ["Guard.lean","translate.py"]
    return {p:digest(HERE/p) for p in files+[name+".cairo" for name in PROGRAMS]}


def review(data):
    if data["sources"] != inputs() or data["proof"] != check(data["B"]):
        raise ValueError("Translation changed")
    for name in PROGRAMS:
        print(name,*[len(data[arm][name]) for arm in "AB"])
    print(data["proof"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    trees = dict(A=WORK/"policy",B=WORK/"induction")
    def pins():
        return {k:dict(**revision(t),tools={f:digest(t/"target/release"/f)
                     for f in ("cairo-compile","sierra-compile")}) for k,t in trees.items()}
    data = dict(revisions=pins(),sources=inputs(),A={},B={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        si,ca = Path(tmp)/"input.sierra",Path(tmp)/"output.casm"
        for arm,tree in trees.items():
            for name in PROGRAMS:
                tools = tree/"target/release"
                subprocess.run([tools/"cairo-compile","-s",HERE/(name+".cairo"),si],
                               cwd=tree,env=ENV,check=True)
                subprocess.run([tools/"sierra-compile",si,ca],cwd=tree,check=True,
                               env=dict(ENV,PRINT_CASM_BYTECODE_OFFSETS="1"))
                data[arm][name] = ca.read_text().splitlines()
    if pins()!=data["revisions"]:
        raise ValueError("Unstable compilation")
    data["proof"] = check(data["B"])
    print(data["proof"])
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")


if __name__=="__main__":
    main()
