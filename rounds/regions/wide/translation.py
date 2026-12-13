"""Check decoded arithmetic and entire printed CASM against explicit Lean templates."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile

from fixtures import HERE, GRAPHS, fixture
from measure import ENV, WORK, digest, revision

FILES = ("../Region.lean", "../../fusion/Fusion.lean", "../../fusion/Emit.lean",
         "../Emit.lean", "Wide.lean", "Emit.lean")
CASES = ("flat_9", "tree", "shared", "mixed_2", "mixed_3", "mixed_9", "debit")
DEBIT = "pub fn debit(a:u128,b:u16,c:u64,d:u32)->u128 {a-b.into()-c.into()-d.into()}\n"
REG = r"\[([af]p) \+ -(\d+)\]"
INS = re.compile(r"\[ap \+ 0\] = "+REG+r" \+ "+REG+r", ap\+\+;")


def sources():
    return {name:digest(HERE/name) for name in (*FILES, "translation.py", "fixtures.py")}


def decode(lines, arity, count):
    code = []
    for step,text in enumerate(lines[:count]):
        m = INS.fullmatch(text)
        if m is None:
            raise ValueError(f"Unknown add-and-push instruction {text!r}")
        row = []
        for reg, offset in (m.groups()[:2],m.groups()[2:]):
            if reg == "fp":
                i = arity + 2 - int(offset)
                if not 0<=i<arity:
                    raise ValueError("Expected a source operand")
            else:
                i = arity + step - int(offset)
                if not arity<=i<arity+step:
                    raise ValueError("Expected a previous arithmetic result")
            row.append(i)
        code.append(tuple(row))
    if len(code)!=count:
        raise ValueError("Missing arithmetic instructions")
    return code


def checks(programs):
    if set(programs)!=set(CASES):
        raise ValueError("Incomplete program set")
    files = [(HERE/name).read_text().removeprefix("import Std\n") for name in FILES]
    start = "import Std\n"+"\n".join(files)+"\nnamespace Wide\nopen Region\n"
    start += "set_option maxRecDepth 8000\nset_option maxHeartbeats 2000000\n"
    proofs, negative = [], []
    for name in CASES:
        debit = name=="debit"
        typed = name.startswith("mixed_") or debit
        widths,source = ([128,16,64,32],[]) if debit else GRAPHS[name]
        n=len(widths)
        lines=programs[name]
        count=n-2 if typed else len(source)
        code=decode(lines,n,count)
        args = " ".join(f"x{i}" for i in range(n))
        inputs = "["+",".join(args.split())+"]"
        hyps = " ".join(f"(_h{i}:x{i} < 2^{w})" for i,w in enumerate(widths))
        render = f"typedCode {str(not debit).lower()}" if typed else "fieldCode"
        if debit:
            goal = f"result (run {inputs} {code}) = x1+x2+x3 ∧ bounded R (run {inputs} {code})"
        else:
            goal = f"{'typedEq' if typed else 'fieldEq'} {inputs} {source} {code}"
        proofs.append(f"""example : defined {n} {source} && defined {n} {code} := by decide +kernel
example : {render} {n} {code} = {json.dumps(lines)} := by decide +kernel
example ({args} : Nat) {hyps} : {goal} := by
  simp [{"run, result, bounded, R" if debit else "typedEq, run, result, bounded, R" if typed else "fieldEq, run, result, bounded, R, P"}]
  omega
""")
        # An incorrect input with the right frame size and stack effect.
        modified=list(lines)
        i,j=code[0]
        modified[0]=modified[0].replace(f"[fp + -{n+2-i}]", f"[fp + -{n+2-j}]")
        corrupt=decode(modified,n,count)
        vector=[int(k==i) for k in range(n)]
        negative.append(f"""example : result (run {vector} {code}) =
    result (run {vector} {corrupt}) := by decide +kernel
""")
        edits = {
            "shared": [(0," < "," <= "),(1,"22","23"),(2,"divmod","mul"),
                       (4,"+ 1]","+ 0]"),(7,"34080","34081"),(8,"rel 6","rel 4"),
                       (11,"77376","77375"),(13,"!= 0","== 0"),(20,"-18","-17")],
            "mixed_3": [(0,"-6","-5"),(2,"rel 7","rel 8"),(11,"-13","-12")],
            "debit": [(0,"+ 1]","+ 2]"),(3,"+ 0]","+ 1]"),(19,"90071","90070")],
        }
        for row,old,new in edits.get(name,[]):
            modified=list(lines)
            at=count+row
            if old not in lines[at]:
                raise ValueError(f"Missing mutation site {name} {row}: {lines[at]}")
            modified[at]=lines[at].replace(old,new)
            negative.append(f"""example : {render} {n} {code} =
    {json.dumps(modified)} := by decide +kernel
""")
    with tempfile.TemporaryDirectory() as tmp:
        file = Path(tmp)/"Validate.lean"
        def run(items):
            file.write_text(start+"\n".join(items)+"\nend Wide\n")
            return subprocess.run(["lean","-DwarningAsError=true",file],text=True,
                                  stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
        ok=run(proofs)
        if ok.returncode or "sorryAx" in ok.stdout or "Wide.sound_complete" not in ok.stdout:
            raise ValueError(ok.stdout[:3500])
        bad=run(negative)
        marker="Tactic `decide` proved that the proposition"
        if bad.returncode==0 or bad.stdout.count(marker)!=len(negative):
            raise ValueError(bad.stdout[:1500])
        return dict(axioms=ok.stdout,programs=len(proofs),rejections=len(negative))


def rebuild():
    tree=WORK/"prefixregions"
    def pins():
        return dict(**revision(tree),tools={name:digest(tree/"target/release"/name)
                                            for name in ("cairo-compile","sierra-compile")})
    data = dict(compiler=pins(),sources=sources(),programs={})
    with tempfile.TemporaryDirectory(dir=WORK) as tmp:
        root = Path(tmp)
        for key in CASES:
            file = root/(key+".cairo")
            file.write_text(DEBIT if key=="debit" else fixture(key))
            si,ca=root/"out.sierra",root/"out.casm"
            for args in [["cairo-compile","-s",file,si],["sierra-compile",si,ca]]:
                subprocess.run([tree/"target/release"/args[0],*args[1:]],cwd=tree,
                               env=ENV,check=True,timeout=120)
            data["programs"][key]=ca.read_text().splitlines()
    data["proof"]=checks(data["programs"])
    if pins()!=data["compiler"] or data["sources"]!=sources():
        raise ValueError("Changed source or tools")
    return data


def review(data):
    if data["sources"]!=sources() or data["proof"]!=checks(data["programs"]):
        raise ValueError("Changed proof or translation")
    print("Validated",data["proof"]["programs"],"CASM listings and rejected",
          data["proof"]["rejections"],"mutations")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("output",type=Path,nargs="?")
    p.add_argument("--rebuild",action="store_true")
    args=p.parse_args()
    if args.output:
        if args.output.exists():
            raise ValueError("Use a new output path")
        result=rebuild()
        with args.output.open("x") as f:
            json.dump(result,f,sort_keys=True,indent=2)
            f.write("\n")
    else:
        data=json.loads((HERE/"translation.json").read_text())
        if args.rebuild:
            if data!=rebuild():
                raise ValueError("Rebuilt listing differs")
            print("Rebuilt all CASM listings and proofs")
        else:
            review(data)
