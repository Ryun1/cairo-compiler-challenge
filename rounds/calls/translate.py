"""Validate the reachable packet entry point against its typed source result."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from bench import WORK, ENV, HERE, NAMES, digest, revision

CELL = r"\[(ap|fp) \+ -([1-9][0-9]*)\]"
CALL = re.compile(r"call rel ([1-9][0-9]*);")
ARG = r"(?:\[(?:ap|fp) \+ -[1-9][0-9]*\]|[0-9]+)"
PUSH = re.compile(r"\[ap \+ 0\] = ("+ARG+r")(?: \+ ("+ARG+r"))?, ap\+\+;")


def arg(s):
    if s.isdecimal():
        return f"(.imm {int(s)})"
    reg,k = re.fullmatch(CELL,s).groups()
    i = int(k)-(3 if reg=="fp" else 1)
    if i < 0:
        raise ValueError(s)
    return f"(.{reg} {i})"


def decode(inst):
    if inst=="ret;":
        return ".ret"
    if m:=CALL.fullmatch(inst):
        return ".call "+m[1]
    if m:=PUSH.fullmatch(inst):
        return f".add {arg(m[1])} {arg(m[2])}" if m[2] else f".push {arg(m[1])}"
    raise ValueError(inst)


def section(name,lines):
    rows = []
    for line in lines:
        inst,pc = line.split(" // ")
        rows.append(f"({int(pc)}, {decode(inst)})")
    return f"""
def {name} : Code := [{', '.join(rows)}]
example : render {name} = {json.dumps(lines)} := by decide
"""


def reachable(lines):
    # Require the resolved offset to be an instruction boundary with no hint.
    pcs = {}
    for i,line in enumerate(lines):
        if not line.startswith("%{"):
            pc = int(line.split(" // ")[1])
            if pcs and pc <= max(pcs):
                raise ValueError("Unordered instruction PCs")
            pcs[pc] = i
    end = lines.index("ret; // 6")+1
    caller = lines[:end]
    inst,pc = caller[-2].split(" // ")
    target = int(pc)+int(CALL.fullmatch(inst)[1])
    start = pcs[target]
    if start < end or lines[start-1].startswith("%{"):
        raise ValueError("Invalid destination")
    stop = next(i+1 for i in range(start,len(lines)) if lines[i].startswith("ret;"))
    return caller,lines[start:stop],target


def check(lines):
    caller,callee,target = reachable(lines)
    prefix = "\n".join((HERE/f).read_text() for f in ("../proof/Arithmetic.lean","Call.lean"))
    prefix += "\nopen Checked Checked.Calls\nset_option maxRecDepth 4096\n"
    theorem = f"""
theorem packet_result (a c : Fin 256) (b d : Fin 65536) :
    entry [d.val,c.val,b.val,a.val] {target} inner 0 outer [] =
      spec a.val b.val c.val d.val := by
  have ha : a.val < 65536 := by omega
  have hc : c.val < 65536 := by omega
  unfold spec
  rw [safe ha b.isLt, safe ha hc, safe ha d.isLt, safe b.isLt hc,
      safe b.isLt d.isLt, safe hc d.isLt]
  rfl
#print axioms packet_result
"""
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"Packet.lean"
        def run(outer,inner):
            path.write_text(prefix+section("outer",outer)+section("inner",inner)+theorem)
            return subprocess.run(["lean","-DwarningAsError=true",path],text=True,timeout=45,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        ok = run(caller,callee)
        if ok.returncode or "sorryAx" in ok.stdout or "'packet_result'" not in ok.stdout:
            raise ValueError(ok.stdout[-2000:])
        for outer,i,old,new in [(True,0,"-6","-5"),(True,4,"rel 246","rel 245"),
                                (False,0,"-5","-4"),(False,6,"= 0","= 1"),
                                (False,7,"-7","-6")]:
            a,b = caller.copy(),callee.copy()
            code = a if outer else b
            code[i] = code[i].replace(old,new)
            if (a,b)==(caller,callee):
                raise ValueError("Ineffective mutation")
            bad = run(a,b)
            if bad.returncode==0 or "rfl" not in bad.stdout:
                raise ValueError((outer,i,bad.stdout[-1400:]))
        return ok.stdout


def inputs():
    files = ["../proof/Arithmetic.lean","Call.lean","Parameters.lean","translate.py"]
    return {p:digest(HERE/p) for p in files+[name+".cairo" for name in NAMES]}


def review(data):
    if data["sources"]!=inputs() or data["proof"]!=check(data["B"]["packet"]):
        raise ValueError("Translation changed")
    if data["A"]["changing"]!=data["B"]["changing"]:
        raise ValueError("Negative control changed")
    for name in NAMES:
        print(name,*[len(data[arm][name]) for arm in "AB"])
    print(data["proof"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    trees = dict(A=WORK/"global",B=WORK/"calls")
    def pins():
        return {k:dict(**revision(t),tools={f:digest(t/"target/release"/f)
                     for f in ("cairo-compile","sierra-compile")}) for k,t in trees.items()}
    data = dict(revisions=pins(),sources=inputs(),A={},B={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        si,ca = Path(tmp)/"input.sierra",Path(tmp)/"output.casm"
        for arm,tree in trees.items():
            for name in NAMES:
                tools = tree/"target/release"
                subprocess.run([tools/"cairo-compile","-s",HERE/(name+".cairo"),si],
                               cwd=tree,env=ENV,check=True)
                subprocess.run([tools/"sierra-compile",si,ca],cwd=tree,check=True,
                               env=dict(ENV,PRINT_CASM_BYTECODE_OFFSETS="1"))
                data[arm][name] = ca.read_text().splitlines()
    if pins()!=data["revisions"] or data["A"]["changing"]!=data["B"]["changing"]:
        raise ValueError("Unstable compilation")
    data["proof"] = check(data["B"]["packet"])
    print(data["proof"])
    with args.output.open("x") as out:
        json.dump(data,out,sort_keys=True,indent=2)
        out.write("\n")


if __name__=="__main__":
    main()
