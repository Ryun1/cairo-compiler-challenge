"""Decode all CASM, round-trip it in Lean and check return values for every legal input."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from run import HERE, WORK, ENV, digest, revision

ARG = r"(?:[0-9]+|\[(?:fp|ap) \+ -[1-9][0-9]*\])"
ADD = re.compile(r"\[ap \+ 0\] = ("+ARG+r")(?: \+ ("+ARG+r"))?, ap\+\+;")
SUB = re.compile(r"("+ARG+r") = \[ap \+ 0\] \+ ("+ARG+r"), ap\+\+;")
SPECS = {
    "sum": ("(a b : Fin 256)", "[b.val,a.val]", "a.val + b.val", 16),
    "sub": ("(a : Fin 65536)", "[a.val]", "65535 - a.val", 32),
    "chain": ("(a b : Fin 256) (c : Fin 65536)", "[c.val,b.val,a.val]",
              "a.val + b.val + c.val + 70000 - 50000", 32),
}


def operand(s):
    if s.isdecimal():
        return f"(.imm {int(s)})"
    reg = s[1:3]
    idx = int(s[7:-1]) - (1 if reg=="ap" else 3)
    if idx < 0:
        raise ValueError(s)
    return f"(.{reg} {idx})"


def decode(line):
    if line == "ret;":
        return ".ret"
    add = ADD.fullmatch(line)
    match = add or SUB.fullmatch(line)
    if match is None:
        raise ValueError(line)
    x,y = match.groups()
    if y is None:
        return ".copy "+operand(x)
    return (".add " if add else ".sub ")+operand(x)+" "+operand(y)


def theorem(name, lines):
    params, frame, result, width = SPECS[name]
    body = ", ".join(map(decode,lines))
    steps = {
        "sum": "rw [reduceAdd (by omega)]",
        "sub": "rw [reduceSub (by omega) (by omega)]",
        "chain": """apply And.intro _ (by omega)
  conv =>
    lhs
    lhs
    lhs
    lhs
    lhs
    lhs
    lhs
    lhs
    rw [Nat.mod_eq_of_lt (by omega)]
  conv =>
    lhs
    lhs
    lhs
    lhs
    lhs
    lhs
    rw [Nat.mod_eq_of_lt (by omega)]
  conv =>
    lhs
    lhs
    lhs
    lhs
    rw [Nat.mod_eq_of_lt (by omega)]
  rw [reduceSub (by omega) (by omega)]""",
    }
    return f"""
def code_{name} : List Instr := [{body}]
example : code_{name}.map Instr.render = {json.dumps(lines)} := by decide
theorem emitted_{name} {params} :
    run {frame} [] code_{name} = some [{result}, 0, 0] ∧
    {result} < 2^{width} := by
  have hp : 2^129 < prime := by decide
  simp only [code_{name}, run, Arg.read, List.getElem?_cons_zero, List.getElem?_cons_succ,
    Option.bind_eq_bind, Option.bind_some, List.take, Option.some.injEq, List.cons.injEq, and_true]
  {steps[name]} <;> omega
#print axioms emitted_{name}
"""


def check(tmp,programs):
    prefix = (HERE/"Arithmetic.lean").read_text()+"\nopen Checked\n"
    def lean(body):
        path = tmp/"Check.lean"
        path.write_text(prefix+body)
        return subprocess.run(["lean","-DwarningAsError=true",path],text=True,
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=12)
    ok = lean("".join(theorem(n,programs[n]) for n in SPECS))
    if ok.returncode or "sorryAx" in ok.stdout or ok.stdout.count("'emitted_") != len(SPECS):
        raise ValueError(ok.stdout[:2000])
    for name,old,new in [("sum","-4","-3"),("sub","65535","65534"),("chain","50000","50001")]:
        altered = [s.replace(old,new) for s in programs[name]]
        bad = lean(theorem(name,altered))
        if not bad.returncode or "omega" not in bad.stdout or altered==programs[name]:
            raise ValueError("Semantic mutation was not rejected for "+name)
    return ok.stdout


def local():
    return {n:digest(HERE/n) for n in ["Arithmetic.lean","translate.py",*(k+".cairo" for k in SPECS)]}


def review(data):
    with tempfile.TemporaryDirectory() as tmp:
        if data["inputs"]!=local() or data["proof"]!=check(Path(tmp),data["programs"]):
            raise ValueError("Different inputs or proof")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("output",type=Path)
    p.add_argument("--candidate",default="proof")
    args = p.parse_args()
    if args.output.exists():
        raise ValueError("Use new path")
    tree = WORK/args.candidate
    tools = tree/"target/release"
    def pin():
        return dict(**revision(tree),tools={name:digest(tools/name) for name in ("cairo-compile","sierra-compile")})
    data = dict(inputs=local(),compiler=pin(),programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        tmp = Path(folder)
        for name in SPECS:
            si,ca = tmp/(name+".sierra"),tmp/(name+".casm")
            subprocess.run([tools/"cairo-compile","-s",HERE/(name+".cairo"),si],cwd=tree,env=ENV,check=True)
            subprocess.run([tools/"sierra-compile",si,ca],cwd=tree,env=ENV,check=True)
            data["programs"][name] = ca.read_text().splitlines()
        data["proof"] = check(tmp,data["programs"])
    if data["compiler"]!=pin():
        raise ValueError("Changed compiler")
    print(data["proof"])
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")


if __name__=="__main__":
    main()
