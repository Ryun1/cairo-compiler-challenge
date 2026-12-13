"""Round-trip both branch programs through a word-addressed Lean CASM subset."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from bench import ENV, HERE, WORK, digest, revision

NAMES = ("select","nested","risk")
ARG = r"(?:[0-9]+|\[(?:fp|ap) \+ -[1-9][0-9]*\])"
PUSH = re.compile(r"\[ap \+ 0\] = ("+ARG+r")(?: \+ ([0-9]+))?, ap\+\+;")
JUMP = re.compile(r"jmp rel ([1-9][0-9]*)(?: if ("+ARG+r") != 0)?;")


def arg(s):
    if s.isdigit():
        return f"(.imm {int(s)})"
    reg = s[1:3]
    pos = int(s[7:-1]) - (3 if reg=="fp" else 1)
    if pos<0:
        raise ValueError(s)
    return f"(.{reg} {pos})"


def decode(line):
    if line=="ret;":
        return ".ret"
    if m := PUSH.fullmatch(line):
        return f".add {arg(m[1])} {m[2]}" if m[2] else f".push {arg(m[1])}"
    if m := JUMP.fullmatch(line):
        return f".jnz {m[1]} {arg(m[2])}" if m[2] else f".jump {m[1]}"
    raise ValueError(line)


def encoded(name, lines):
    body = ", ".join(map(decode,lines))
    return f"""
def {name}Code : List Command := [{body}]
example : {name}Code.map Command.render = {json.dumps(lines)} := by decide
"""


def inputs():
    paths = ["Merge.lean","Branch.lean","../proof/Arithmetic.lean","translate.py"]
    return {k:digest(HERE/k) for k in paths+[n+".cairo" for n in NAMES]}


def proof(programs):
    prefix = "\n".join((HERE/name).read_text() for name in
                       ("../proof/Arithmetic.lean","Merge.lean","Branch.lean"))
    prefix += "\nopen Checked Checked.Branch\nset_option maxRecDepth 4096\n"
    def check(folder, code):
        file = Path(folder)/"Compiled.lean"
        file.write_text(prefix+encoded("single",code["select"])+encoded("double",code["nested"])+"""
theorem emitted_single (f : Bool) (a : Fin 256) (b : Fin 65536) :
    exec [b.val,a.val,f.toNat] 9 singleCode [] =
    (expected (if f then a.val else b.val) 513).map (fun v => [v,0,0]) := by
  rw [selected f a b]
  cases f <;> rfl

theorem emitted_double (f g : Bool) (a : Fin 256) (b : Fin 65536) :
    let x := if f then a.val else b.val
    exec [b.val,a.val,g.toNat,f.toNat] 13 doubleCode [] =
    (expected (if g then x else 80000) 17).map (fun v => [v,x,0]) := by
  dsimp only
  rw [nested f g a b]
  cases f <;> cases g <;> rfl

#print axioms emitted_single
#print axioms emitted_double
""")
        return subprocess.run(["lean","-DwarningAsError=true",file],text=True,timeout=25,
                              stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    with tempfile.TemporaryDirectory() as folder:
        ok = check(folder,programs)
        if ok.returncode or "sorryAx" in ok.stdout or ok.stdout.count("'emitted_")!=2:
            raise ValueError(ok.stdout[:2400])
        for key,line,old,new in [("select",0,"rel 5","rel 4"),("select",4,"513","514"),
                                 ("nested",4,"-5","-6"),("nested",10,"-4","-3")]:
            changed = {name:lines.copy() for name,lines in programs.items()}
            changed[key][line] = changed[key][line].replace(old,new)
            bad = check(folder,changed)
            if bad.returncode==0 or "rfl" not in bad.stdout or changed==programs:
                raise ValueError("Wrong mutation response: "+str((key,line))+bad.stdout[-1300:])
        return ok.stdout


def review(data):
    if data["inputs"]!=inputs() or data["proof"]!=proof(data["B"]):
        raise ValueError("Changed evidence")
    if data["A"]["risk"]!=data["B"]["risk"]:
        raise ValueError("Unexpected unbounded branch rewrite")
    print(data["proof"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--baseline",default="proof")
    parser.add_argument("--candidate",default="global")
    args = parser.parse_args()
    if args.output.exists():
        raise ValueError("Use a fresh path")
    trees = {"A":WORK/args.baseline,"B":WORK/args.candidate}
    tools = {a:t/"target/release" for a,t in trees.items()}
    def pins():
        return {a:dict(**revision(t),tools={n:digest(tools[a]/n)
                        for n in ["cairo-compile","sierra-compile"]}) for a,t in trees.items()}
    data = dict(inputs=inputs(),revisions=pins(),A={},B={})
    with tempfile.TemporaryDirectory(dir=WORK) as folder:
        tmp = Path(folder)
        for arm in "AB":
            for name in NAMES:
                si,ca = tmp/(name+".sierra"),tmp/(name+".casm")
                for cmd in [[tools[arm]/"cairo-compile","-s",HERE/(name+".cairo"),si],
                            [tools[arm]/"sierra-compile",si,ca]]:
                    subprocess.run(cmd,env=ENV,cwd=trees[arm],check=True)
                data[arm][name] = ca.read_text().splitlines()
    data["proof"] = proof(data["B"])
    if pins()!=data["revisions"] or data["A"]["risk"]!=data["B"]["risk"]:
        raise ValueError("Changed compiler or negative control")
    print(data["proof"])
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")


if __name__=="__main__":
    main()
